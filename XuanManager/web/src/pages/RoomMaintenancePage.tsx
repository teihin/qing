import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, jsonBody } from "../api";
import { Button, EmptyState, Field, LoadingBlock, Modal, PageHeader } from "../components/ui";
import { formatBeijingDateTime } from "../time";
import type {
  ClubRoomItem,
  ClubRoomParticipant,
  ClubRoomQueryTarget,
  ClubRoomsResponse,
  RoomMaintenanceClubOption,
  RoomMaintenanceOptionsResponse,
  RoomMaintenanceUnionOption,
  RoomRobotBatchRedirectResult,
  RoomRobotRedirectResult,
} from "../types";

type RoomQueryScope = "club" | "union";
type ActiveQuery = { scope: RoomQueryScope; id: string; isHaveSite: boolean };
type RobotActionRequest = { mode: "assign" | "rematch"; robots: { robotId: number; name: string }[]; roomId: number };

type ClubRoomWireItem = Omit<Partial<ClubRoomItem>, "players"> & {
  room_id?: number;
  union_name?: string;
  room_status?: string;
  play_mode?: string;
  special_rule?: string[];
  round_count?: number;
  game_round?: number;
  player_and_watcher_count?: number;
  max_number?: number;
  create_datetime?: string;
  creater_name?: string;
  creater_guuid?: string;
  club_guuid?: string;
  player_list?: string[];
  room_count?: number;
  robot_count?: number;
  players?: ClubRoomParticipantWireItem[];
};
type ClubRoomParticipantWireItem = Partial<Omit<ClubRoomParticipant, "seatNo">> & {
  seatNo?: number | null;
  player_id?: string;
  player_name?: string;
  is_robot?: boolean;
  robot_id?: number;
  terminal_no?: string;
  seat_no?: number | null;
  net_win?: number;
};
type ClubRoomTargetWire = Partial<ClubRoomQueryTarget> & { query_id?: string; club_id?: string };
type ClubRoomsWireResponse = Partial<Omit<ClubRoomsResponse, "rooms" | "target">> & {
  rooms?: ClubRoomWireItem[];
  target?: ClubRoomTargetWire;
};
type RoomUnionOptionWire = Partial<RoomMaintenanceUnionOption> & { union_id?: string; union_name?: string; owner_club_id?: string; owner_club_name?: string };
type RoomClubOptionWire = Partial<RoomMaintenanceClubOption> & { club_id?: string; club_name?: string };
type RoomOptionsWireResponse = { unions?: RoomUnionOptionWire[]; clubs?: RoomClubOptionWire[] };

/**
 * 房间维护（只读）。
 *
 * 页面直接选择已生效的 V2 联盟或未加入联盟的俱乐部，选中即查询当前可见房间。
 * 联盟由后端按 club_union_info.club_guuid 解析到总群主俱乐部后再调用游戏命令。
 */
export default function RoomMaintenancePage({ notify }: {
  can: (permission: string) => boolean;
  notify: (message: string, kind?: "success" | "error" | "warning") => void;
}) {
  const [options, setOptions] = useState<RoomMaintenanceOptionsResponse | null>(null);
  const [optionsLoading, setOptionsLoading] = useState(true);
  const [optionsError, setOptionsError] = useState("");
  const [selectedKey, setSelectedKey] = useState("");
  const [data, setData] = useState<ClubRoomsResponse | null>(null);
  const [onlyAvailable, setOnlyAvailable] = useState(false);
  const [query, setQuery] = useState<ActiveQuery | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [expandedRooms, setExpandedRooms] = useState<Record<number, boolean>>({});
  const [selectedRobots, setSelectedRobots] = useState<Record<number, number[]>>({});
  const [robotAction, setRobotAction] = useState<RobotActionRequest | null>(null);
  const requestSeq = useRef(0);

  const loadOptions = useCallback(async () => {
    setOptionsLoading(true);
    setOptionsError("");
    try {
      const response = await api<RoomOptionsWireResponse>("/api/game/room-maintenance/options");
      setOptions(normalizeRoomMaintenanceOptions(response));
    } catch (reason) {
      const message = reason instanceof ApiError ? reason.message : "读取查询范围失败";
      setOptions(null);
      setOptionsError(message);
      notify(message, "error");
    } finally {
      setOptionsLoading(false);
    }
  }, [notify]);

  useEffect(() => { void loadOptions(); }, [loadOptions]);

  const load = useCallback(async (target: ActiveQuery) => {
    const seq = ++requestSeq.current;
    setLoading(true);
    setLoadError("");
    try {
      const params = new URLSearchParams({
        scope: target.scope,
        id: target.id,
        isHaveSite: target.isHaveSite ? "1" : "0",
      });
      const response = await api<ClubRoomsWireResponse>(`/api/game/room-maintenance/rooms?${params.toString()}`);
      if (seq !== requestSeq.current) return;
      setData(normalizeClubRoomsResponse(response, target));
      setExpandedRooms({});
      setSelectedRobots({});
    } catch (reason) {
      if (seq !== requestSeq.current) return;
      const message = reason instanceof ApiError ? reason.message : "俱乐部房间列表加载失败";
      setData(null);
      setExpandedRooms({});
      setSelectedRobots({});
      setLoadError(message);
      notify(message, "error");
    } finally {
      if (seq === requestSeq.current) setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    if (query) void load(query);
  }, [load, query]);

  const selectOption = (key: string) => {
    setSelectedKey(key);
    requestSeq.current += 1;
    setData(null);
    setExpandedRooms({});
    setSelectedRobots({});
    setLoadError("");
    const target = parseOptionKey(key);
    if (!target) {
      setQuery(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setQuery({ scope: target.scope, id: target.id, isHaveSite: onlyAvailable });
  };

  const changeOnlyAvailable = (checked: boolean) => {
    setOnlyAvailable(checked);
    if (query) {
      setLoading(true);
      setLoadError("");
      setQuery({ scope: query.scope, id: query.id, isHaveSite: checked });
    }
  };

  const resetSelection = () => {
    requestSeq.current += 1;
    setSelectedKey("");
    setData(null);
    setExpandedRooms({});
    setSelectedRobots({});
    setOnlyAvailable(false);
    setQuery(null);
    setLoading(false);
    setLoadError("");
  };

  const toggleRoomRobots = (roomId: number) => {
    setExpandedRooms((current) => ({ ...current, [roomId]: !current[roomId] }));
  };

  const toggleRobotSelection = (roomId: number, robotId: number) => {
    setSelectedRobots((current) => {
      const selected = current[roomId] ?? [];
      return { ...current, [roomId]: selected.includes(robotId) ? selected.filter((id) => id !== robotId) : [...selected, robotId] };
    });
  };

  const setRoomRobotSelection = (roomId: number, robotIds: number[], selected: boolean) => {
    setSelectedRobots((current) => {
      const existing = new Set(current[roomId] ?? []);
      robotIds.forEach((id) => { if (selected) existing.add(id); else existing.delete(id); });
      return { ...current, [roomId]: Array.from(existing) };
    });
  };

  const clearRoomRobotSelection = (roomId: number) => {
    setSelectedRobots((current) => ({ ...current, [roomId]: [] }));
  };

  const optionCount = (options?.unions.length ?? 0) + (options?.clubs.length ?? 0);
  const targetTitle = data
    ? data.target.scope === "union"
      ? data.target.unionName || data.target.unionId || "联盟房间"
      : data.target.clubName || data.target.clubId
    : "";
  const targetDetail = data
    ? [
      `俱乐部 ${data.target.clubId}`,
      data.target.unionId
        ? `联盟 ${data.target.unionName || data.target.unionId}`
        : data.target.unionName ? `所属联盟 ${data.target.unionName}` : "",
      data.target.creatorName || data.target.creatorId
        ? `创建者 ${data.target.creatorName || data.target.creatorId}${data.target.creatorName && data.target.creatorId ? `（${data.target.creatorId}）` : ""}`
        : "",
    ].filter(Boolean).join(" · ")
    : "";

  return <div className="page-stack">
    <PageHeader
      eyebrow="CLUB ROOM DIRECTORY"
      title="房间维护"
      description="直接选择已生效的 V2 联盟或未加入联盟的俱乐部，选中后立即查询当前可见房间。本页只读，不提供解散或创建开关操作。"
      actions={<div className="room-maintenance-header-actions">
        <span className="readonly-badge"><i />只读展示</span>
        <Button variant="secondary" onClick={() => { if (query) void load(query); }} disabled={!query || loading}>{loading ? "正在刷新…" : "刷新实时列表"}</Button>
      </div>}
    />

    <section className="room-maintenance-metrics">
      <article><span>查询对象</span><strong title={data ? targetTitle : undefined}>{data ? targetTitle : "—"}</strong><p>{data ? targetDetail : optionsLoading ? "正在读取可选范围" : "从上方选择联盟或未加入联盟的俱乐部"}</p></article>
      <article><span>可见房间</span><strong>{data?.total ?? "—"}</strong><p>{data ? `游戏中 ${data.playingCount} · 准备 ${data.readyCount} · 玩家+观战 ${data.playerAndWatcherCount}` : "总数按接口返回的房间数组计数"}</p></article>
      <article className="room-maintenance-live"><span>数据来源</span><strong>{data ? "KB 实时房间" : loading ? "查询中" : loadError ? "读取异常" : "等待选择"}</strong><p>{data ? `刷新于 ${formatBeijingDateTime(data.refreshedAt)}` : "读取失败时清空列表，不保留旧房间或历史缓存"}</p></article>
    </section>

    <section className="panel club-room-filter">
      <div className="club-room-filter__copy">
        <span>CLUB / UNION PICKER</span>
        <strong>直接选择查询对象</strong>
        <p>只列出已生效的 V2 联盟和未加入联盟的启用俱乐部；选中即自动查询，无需输入编号。一次返回全部可见房间，不在前端分页。</p>
      </div>
      <div className="club-room-picker">
        {optionsError ? <div className="form-error club-room-picker__error"><span>!</span><div>{optionsError} <button type="button" className="player-profile-link" onClick={() => void loadOptions()}>重新读取</button></div></div> : (
          <label className="club-room-filter__choice">
            <span>联盟 / 未入盟俱乐部</span>
            <select value={selectedKey} disabled={optionsLoading} onChange={(event) => selectOption(event.target.value)}>
              <option value="">{optionsLoading ? "正在读取可选范围…" : optionCount === 0 ? "暂无可选联盟或俱乐部" : "请选择联盟或未加入联盟的俱乐部"}</option>
              {options && options.unions.length > 0 && <optgroup label={`联盟（${options.unions.length}）`}>
                {options.unions.map((union) => <option key={`union:${union.unionId}`} value={`union:${union.unionId}`}>{union.unionName || `联盟 ${union.unionId}`}（联盟ID {union.unionId}）· 总群主俱乐部 {union.ownerClubName || union.ownerClubId}{union.ownerClubName ? `（${union.ownerClubId}）` : ""}</option>)}
              </optgroup>}
              {options && options.clubs.length > 0 && <optgroup label={`未加入联盟的俱乐部（${options.clubs.length}）`}>
                {options.clubs.map((club) => <option key={`club:${club.clubId}`} value={`club:${club.clubId}`}>{club.clubName || `俱乐部 ${club.clubId}`}（俱乐部ID {club.clubId}）</option>)}
              </optgroup>}
            </select>
          </label>
        )}
        <label className="club-room-filter__check"><input type="checkbox" checked={onlyAvailable} disabled={optionsLoading || Boolean(optionsError)} onChange={(event) => changeOnlyAvailable(event.target.checked)} /><span>仅看有空位</span></label>
        <div className="club-room-filter__actions"><button type="button" className="club-room-filter__clear" onClick={resetSelection} disabled={!selectedKey && !data && !loadError}>清空</button></div>
        {options && !optionsError && <p className="club-room-picker__summary">可选：{options.unions.length} 个联盟 · {options.clubs.length} 个未入盟俱乐部；选中后自动查询</p>}
      </div>
    </section>

    <section className="panel club-room-panel">
      <header className="panel__header club-room-panel__header">
        <div><span className="eyebrow">VISIBLE CLUB ROOMS</span><h2>{data ? targetTitle : "房间列表"}</h2></div>
        {data && <span>共 {data.total} 个房间</span>}
      </header>
      {loading && !data ? <LoadingBlock label="正在查询所选范围的俱乐部房间" /> : loadError ? (
        <div className="room-maintenance-load-error"><div className="operation-warning operation-warning--danger"><strong>俱乐部房间列表读取失败</strong><p>{loadError}。当前页面已清空房间列表，不回退显示账号历史房间或缓存数据。</p></div><Button variant="secondary" onClick={() => { if (query) void load(query); }}>重新读取</Button></div>
      ) : !query ? <EmptyState title="请选择查询对象" description="从上方下拉框选择联盟或未加入联盟的俱乐部，选中后自动查询，无需输入编号。" /> : !data || data.rooms.length === 0 ? <EmptyState title="当前查询范围内没有可见房间" description="游戏服返回了空列表：该联盟/俱乐部当前没有可见房间，或「仅看有空位」筛选未命中。" /> : (
        <div className={`table-wrap club-room-table-wrap ${loading ? "is-loading" : ""}`}>
          <table className="club-room-table">
            <thead><tr><th>房间</th><th>状态</th><th>机器人</th><th>局数</th><th>玩家+观战 / 上限</th><th>在座玩家</th><th>剩余时间</th><th>创建时间（北京时间）</th><th>创建者</th></tr></thead>
            <tbody>
              {data.rooms.map((room) => {
                const detailOpen = Boolean(expandedRooms[room.roomId]);
                const participantNetTotal = room.players.reduce((sum, player) => sum + player.netWin, 0);
                const robotParticipants = room.players.filter((player) => player.isRobot).length;
                const humanParticipants = room.players.length - robotParticipants;
                const canExpand = room.players.length > 0 || room.robotCount > 0;
                const selectableRobots = room.players.filter((player) => player.isRobot && (player.robotId || 0) > 0);
                const selectedIds = selectedRobots[room.roomId] ?? [];
                const selectedSet = new Set(selectedIds);
                const selectedTargets = selectableRobots.filter((player) => selectedSet.has(player.robotId as number)).map((player) => ({ robotId: player.robotId as number, name: robotDisplayName(player) }));
                const allSelected = selectableRobots.length > 0 && selectedTargets.length === selectableRobots.length;
                return <Fragment key={room.roomId}>
                  <tr className={`club-room-row ${detailOpen ? "is-expanded" : ""}`}>
                    <td><strong className="room-list-id">{room.roomId}</strong><small className="cell-subtitle">{room.clubGuuid ? `俱乐部 ${room.clubGuuid}${room.unionName ? ` · ${room.unionName}` : ""}` : room.unionName || "—"}</small></td>
                    <td><span className={`club-room-status ${roomStatusClass(room.roomStatus)}`}>{room.roomStatus || "未知状态"}</span></td>
                    <td>{canExpand ? <button type="button" className={`club-room-robot-toggle ${detailOpen ? "is-open" : ""}`} aria-expanded={detailOpen} onClick={() => toggleRoomRobots(room.roomId)} title="点击查看房间内在桌机器人与真人"><b>{room.robotCount}</b> 台 <i>{detailOpen ? "▴" : "▾"}</i></button> : <span className="club-room-robot-none">0 台</span>}</td>
                    <td>{room.roundCount} / {room.gameRound >= 99999 ? "不限" : room.gameRound}</td>
                    <td>{room.playerAndWatcherCount} / {room.maxNumber || "—"}</td>
                    <td>{room.playerList.length > 0 ? <span className="club-room-players">{room.playerList.join("、")}</span> : "—"}</td>
                    <td><span className="club-room-remark">{room.remark || "—"}</span></td>
                    <td>{formatBeijingDateTime(room.createDatetime)}</td>
                    <td><strong>{room.creatorName || "—"}</strong>{room.creatorGuuid && <small className="cell-subtitle">ID：{room.creatorGuuid}</small>}</td>
                  </tr>
                  {detailOpen && <tr className="club-room-robot-detail-row">
                    <td colSpan={9}>
                      <div className="club-room-robot-detail">
                        <div className="club-room-robot-detail__head">
                          <div><strong>房间 {room.roomId} 的在桌玩家与输赢</strong><small>在桌机器人 {robotParticipants} 台 · 在桌真人 {humanParticipants} 人 · 总输赢按本房已结算逐局分数合计（正数赢 / 负数输）</small></div>
                          <span>合计 <b className={`room-score ${robotNetClass(participantNetTotal)}`}>{formatSignedPoints(participantNetTotal)}</b></span>
                        </div>
                        {room.players.length === 0 ? <p className="club-room-robot-empty">当前没有在桌玩家</p> : (
                          <>
                            {selectableRobots.length > 0 && <div className="club-room-robot-batch">
                              <span>已选 <b>{selectedTargets.length}</b> / {selectableRobots.length} 台可调度机器人</span>
                              <div className="club-room-robot-batch__actions">
                                <button type="button" className="is-primary" disabled={selectedTargets.length === 0} onClick={() => setRobotAction({ mode: "assign", robots: selectedTargets, roomId: room.roomId })}>指派到房间</button>
                                <button type="button" className="is-danger" disabled={selectedTargets.length === 0} onClick={() => setRobotAction({ mode: "rematch", robots: selectedTargets, roomId: room.roomId })}>退出重找</button>
                                <button type="button" disabled={selectedTargets.length === 0} onClick={() => clearRoomRobotSelection(room.roomId)}>清空选择</button>
                              </div>
                            </div>}
                            <div className="table-wrap">
                              <table className="club-room-robot-table">
                                <thead><tr><th className="club-room-select-cell"><input type="checkbox" checked={allSelected} disabled={selectableRobots.length === 0} onChange={(event) => setRoomRobotSelection(room.roomId, selectableRobots.map((player) => player.robotId as number), event.target.checked)} title="全选本房可调度机器人" aria-label="全选本房可调度机器人" /></th><th>玩家</th><th>类型</th><th>玩家ID</th><th>座位</th><th>状态</th><th>本房局数</th><th>本房总输赢</th><th>操作</th></tr></thead>
                                <tbody>
                                  {room.players.map((player, index) => <tr key={player.playerId || `robot-${player.robotId || index}`}>
                                    <td className="club-room-select-cell">{player.isRobot && (player.robotId || 0) > 0 ? <input type="checkbox" checked={selectedSet.has(player.robotId as number)} onChange={() => toggleRobotSelection(room.roomId, player.robotId as number)} aria-label={`选择机器人 ${robotDisplayName(player)}`} /> : null}</td>
                                    <td><strong>{player.playerName || player.terminalNo || (player.isRobot ? `机器人 ${player.robotId || ""}` : player.playerId || "未知玩家")}</strong><small className="cell-subtitle">{player.isRobot ? ([player.terminalNo, player.account].filter(Boolean).join(" · ") || (player.robotId ? `机器人ID ${player.robotId}` : "机器人账号")) : "真人玩家"}</small></td>
                                    <td><span className={`club-room-player-kind ${player.isRobot ? "is-robot" : "is-human"}`}>{player.isRobot ? "机器人" : "真人"}</span></td>
                                    <td><code>{player.playerId || "—"}</code></td>
                                    <td>{participantSeatText(player)}</td>
                                    <td>{player.isRobot && player.status ? <span className={`club-room-robot-status is-${robotStatusTone(player.status)}`}>{robotStatusLabel(player.status)}</span> : <span className="muted">—</span>}</td>
                                    <td>{player.rounds} 局</td>
                                    <td><strong className={`room-score ${robotNetClass(player.netWin)}`} title="本房已结算逐局输赢合计">{formatSignedPoints(player.netWin)}</strong></td>
                                    <td>{player.isRobot && player.robotId ? <div className="row-actions club-room-robot-actions"><button type="button" onClick={() => setRobotAction({ mode: "assign", robots: [{ robotId: player.robotId as number, name: robotDisplayName(player) }], roomId: room.roomId })} title="完成当前局后指派到其他房间">指派</button><button type="button" className="is-danger" onClick={() => setRobotAction({ mode: "rematch", robots: [{ robotId: player.robotId as number, name: robotDisplayName(player) }], roomId: room.roomId })} title="完成当前局后退出房间并重新找房">退出重找</button></div> : <span className="muted">—</span>}</td>
                                  </tr>)}
                                </tbody>
                              </table>
                            </div>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>}
                </Fragment>;
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
    {robotAction && data && <RoomRobotActionModal action={robotAction} rooms={data.rooms} onClose={() => setRobotAction(null)} onDone={(message, kind) => { setRobotAction(null); notify(message, kind); if (query) void load(query); }} />}
  </div>;
}

function RoomRobotActionModal({ action, rooms, onClose, onDone }: {
  action: RobotActionRequest;
  rooms: ClubRoomItem[];
  onClose: () => void;
  onDone: (message: string, kind: "success" | "warning" | "error") => void;
}) {
  const candidates = rooms.filter((room) => room.roomId !== action.roomId);
  const [targetRoomId, setTargetRoomId] = useState(String(candidates[0]?.roomId ?? ""));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { robots, mode, roomId } = action;
  const assigning = mode === "assign";
  const count = robots.length;
  const single = count === 1;
  const firstName = robots[0]?.name || "机器人";
  const displayName = single ? firstName : `${firstName} 等 ${count} 台`;
  const canSubmit = !busy && count > 0 && (!assigning || Number(targetRoomId) > 0);
  const submit = async () => {
    if (!canSubmit) return;
    setBusy(true);
    setError("");
    try {
      const actionName = assigning ? "assign" : "rematch";
      const target = assigning ? Number(targetRoomId) : 0;
      if (single) {
        const result = await api<RoomRobotRedirectResult>(`/api/game/room-maintenance/robots/${encodeURIComponent(String(robots[0].robotId))}/redirect`, {
          method: "POST",
          ...jsonBody({ action: actionName, targetRoomId: target }),
        });
        onDone(result.message, "success");
        return;
      }
      const result = await api<RoomRobotBatchRedirectResult>("/api/game/room-maintenance/robots/redirect-batch", {
        method: "POST",
        ...jsonBody({ robotIds: robots.map((robot) => robot.robotId), action: actionName, targetRoomId: target }),
      });
      const failed = result.results.filter((item) => !item.ok);
      const firstFailure = failed[0];
      if (result.queued === 0) {
        const detail = firstFailure ? `（机器人 ${firstFailure.robotId}：${firstFailure.message}）` : "";
        setError(`没有机器人成功入队${detail}`);
        return;
      }
      if (failed.length > 0) {
        const detail = firstFailure ? `机器人 ${firstFailure.robotId}：${firstFailure.message}` : "状态异常";
        onDone(`已下发 ${result.queued}/${result.requested} 台机器人${assigning ? `到房间 ${target}` : "退出重找"}，将在完成各自当前局后执行；${failed.length} 台未下发：${detail}`, "warning");
        return;
      }
      onDone(`已下发 ${result.queued} 台机器人${assigning ? `到房间 ${target}：完成各自当前一局后前往目标房；若目标房没有位置，则继续原自动找房流程` : "：完成各自当前一局后退出当前房并重新找房"}`, "success");
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "机器人改房指令下发失败");
    } finally {
      setBusy(false);
    }
  };
  return <Modal title={`${assigning ? "指派机器人" : "退出房间重新找房"} · ${single ? displayName : `${count} 台机器人`}`} eyebrow="ROBOT ROOM ACTION" onClose={onClose}>
    <div className="balance-adjust-player">
      <span>{single ? displayName.slice(0, 1) || "机" : "机"}</span>
      <div><strong>{single ? displayName : `${count} 台机器人`}</strong><p>{single ? `机器人ID ${robots[0].robotId} · 当前房间 ${roomId}` : `${robots.slice(0, 4).map((robot) => robot.name).join("、")}${count > 4 ? " 等" : ""} · 当前房间 ${roomId}`}</p></div>
      <em>{single ? "机器人" : "批量调度"}</em>
    </div>
    <div className="sensitive-operation-notice"><strong>需要先完成当前这一局</strong><p>{single ? "指令会立即下发到机器人所在 Worker；如果机器人正在牌局中，会等待本局结算上报后才离房执行。当前没有进行中的牌局时会立即执行。" : `已选 ${count} 台机器人，指令会分别下发到各自所在 Worker；正在牌局中的机器人等自己这局结算上报后再离房执行，当前没有进行中牌局的机器人立即执行。`}</p></div>
    {assigning ? (candidates.length === 0 ? <div className="operation-warning operation-warning--danger"><strong>当前列表没有其他可指派房间</strong><p>请先切换查询范围或稍后刷新房间列表，再进行指派。</p></div> : (
      <div className="form-grid form-grid--single"><Field label="目标房间" hint="所选机器人完成各自当前局后离开各自当前房并进入目标房；若目标房没有位置或进入失败，立即继续各自原来的自动找房流程">
        <select value={targetRoomId} disabled={busy} onChange={(event) => { setTargetRoomId(event.target.value); setError(""); }}>
          {candidates.map((room) => <option key={room.roomId} value={room.roomId}>房间 {room.roomId} · {room.roomStatus || "未知状态"} · 局数 {room.roundCount}/{room.gameRound >= 99999 ? "不限" : room.gameRound} · {room.playerAndWatcherCount}/{room.maxNumber || "—"} 人 · 机器人 {room.robotCount} 台</option>)}
        </select>
      </Field></div>
    )) : <div className="operation-warning"><strong>完成后退出并重新找房</strong><p>{single ? `本局结束后机器人会离开房间 ${roomId}` : `所选机器人完成各自当前局后离开房间 ${roomId}`}，暂时避开该房间并按各自原来的自动找房流程重新匹配。</p></div>}
    {error && <div className="form-error"><span>!</span>{error}</div>}
    <div className="form-actions"><Button type="button" variant="secondary" disabled={busy} onClick={onClose}>取消</Button><Button type="button" variant={assigning ? "primary" : "danger"} disabled={!canSubmit} onClick={() => void submit()}>{busy ? "正在下发…" : `${assigning ? "确认指派" : "确认退出重找"}${single ? "" : ` ${count} 台`}`}</Button></div>
  </Modal>;
}

function parseOptionKey(key: string): { scope: RoomQueryScope; id: string } | null {
  const separator = key.indexOf(":");
  if (separator <= 0) return null;
  const scope = key.slice(0, separator);
  const id = key.slice(separator + 1).trim();
  if ((scope !== "union" && scope !== "club") || !/^\d{6}$/.test(id)) return null;
  return { scope: scope as RoomQueryScope, id };
}

function normalizeRoomMaintenanceOptions(response: RoomOptionsWireResponse): RoomMaintenanceOptionsResponse {
  const unions = new Map<string, RoomMaintenanceUnionOption>();
  for (const raw of Array.isArray(response.unions) ? response.unions : []) {
    const item: RoomMaintenanceUnionOption = {
      unionId: textValue(raw.unionId ?? raw.union_id),
      unionName: textValue(raw.unionName ?? raw.union_name),
      ownerClubId: textValue(raw.ownerClubId ?? raw.owner_club_id),
      ownerClubName: textValue(raw.ownerClubName ?? raw.owner_club_name),
    };
    if (item.unionId && item.ownerClubId && !unions.has(item.unionId)) unions.set(item.unionId, item);
  }
  const clubs = new Map<string, RoomMaintenanceClubOption>();
  for (const raw of Array.isArray(response.clubs) ? response.clubs : []) {
    const item: RoomMaintenanceClubOption = {
      clubId: textValue(raw.clubId ?? raw.club_id),
      clubName: textValue(raw.clubName ?? raw.club_name),
    };
    if (item.clubId && !clubs.has(item.clubId)) clubs.set(item.clubId, item);
  }
  return { unions: Array.from(unions.values()), clubs: Array.from(clubs.values()) };
}

function roomStatusClass(statusText: string): string {
  const status = statusText.toLowerCase();
  if (status.includes("游戏") || status.includes("playing") || status.includes("running")) return "is-playing";
  if (status.includes("准备") || status.includes("等待") || status.includes("wait") || status.includes("ready")) return "is-waiting";
  return "is-ready";
}

function normalizeClubRoomsResponse(response: ClubRoomsWireResponse, query: ActiveQuery): ClubRoomsResponse {
  const rooms = Array.isArray(response.rooms) ? response.rooms.map(normalizeClubRoomItem) : [];
  const rawTarget = response.target ?? {};
  const normalizedScope: RoomQueryScope = rawTarget.scope === "union" ? "union" : rawTarget.scope === "club" ? "club" : query.scope;
  const firstRoom = rooms[0];
  const target: ClubRoomQueryTarget = {
    scope: normalizedScope,
    queryId: textValue(rawTarget.queryId ?? rawTarget.query_id) || query.id,
    clubId: textValue(rawTarget.clubId ?? rawTarget.club_id) || firstRoom?.clubGuuid || "",
    clubName: textValue(rawTarget.clubName),
    creatorId: textValue(rawTarget.creatorId),
    creatorName: textValue(rawTarget.creatorName),
    creatorInviteCode: textValue(rawTarget.creatorInviteCode),
    unionId: textValue(rawTarget.unionId) || (normalizedScope === "union" ? query.id : ""),
    unionName: textValue(rawTarget.unionName) || rooms.find((room) => room.unionName)?.unionName || "",
  };
  const playerAndWatcherCount = response.playerAndWatcherCount ?? rooms.reduce((sum, room) => sum + room.playerAndWatcherCount, 0);
  const playingCount = response.playingCount ?? rooms.filter((room) => roomStatusClass(room.roomStatus) === "is-playing").length;
  const readyCount = response.readyCount ?? rooms.filter((room) => room.roomStatus.trim() === "准备").length;
  return {
    available: Boolean(response.available),
    target,
    rooms,
    total: response.total ?? rooms.length,
    playerAndWatcherCount,
    playingCount,
    readyCount,
    source: textValue(response.source),
    message: textValue(response.message),
    refreshedAt: textValue(response.refreshedAt),
  };
}

export function normalizeClubRoomItem(room: ClubRoomWireItem): ClubRoomItem {
  const players = Array.isArray(room.players) ? room.players.map(normalizeClubRoomParticipant) : [];
  return {
    roomId: numberValue(room.roomId ?? room.room_id),
    unionName: textValue(room.unionName ?? room.union_name),
    roomStatus: textValue(room.roomStatus ?? room.room_status),
    playMode: textValue(room.playMode ?? room.play_mode),
    specialRule: stringList(room.specialRule ?? room.special_rule),
    roundCount: numberValue(room.roundCount ?? room.round_count),
    gameRound: numberValue(room.gameRound ?? room.game_round),
    remark: textValue(room.remark),
    playerAndWatcherCount: numberValue(room.playerAndWatcherCount ?? room.player_and_watcher_count),
    maxNumber: numberValue(room.maxNumber ?? room.max_number),
    createDatetime: textValue(room.createDatetime ?? room.create_datetime),
    creatorName: textValue(room.creatorName ?? room.creater_name),
    creatorGuuid: textValue(room.creatorGuuid ?? room.creater_guuid),
    clubGuuid: textValue(room.clubGuuid ?? room.club_guuid),
    playerList: stringList(room.playerList ?? room.player_list),
    roomCount: numberValue(room.roomCount ?? room.room_count),
    robotCount: numberValue(room.robotCount ?? room.robot_count ?? players.filter((player) => player.isRobot).length),
    players,
  };
}

export function normalizeClubRoomParticipant(player: ClubRoomParticipantWireItem): ClubRoomParticipant {
  return {
    playerId: textValue(player.playerId ?? player.player_id),
    playerName: textValue(player.playerName ?? player.player_name),
    isRobot: Boolean(player.isRobot ?? player.is_robot),
    robotId: numberValue(player.robotId ?? player.robot_id),
    terminalNo: textValue(player.terminalNo ?? player.terminal_no),
    account: textValue(player.account),
    seatNo: nullableNumber(player.seatNo ?? player.seat_no),
    status: textValue(player.status),
    rounds: numberValue(player.rounds),
    netWin: numberValue(player.netWin ?? player.net_win),
  };
}

const robotStatusLabels: Record<string, string> = {
  created: "已创建", entering: "进入中", idle: "空闲", seated: "已入座", playing: "游戏中",
  paused: "已暂停", draining: "收尾中", shortage: "金币不足", faulted: "异常", offline: "离线", stopped: "已停止",
};

function robotStatusLabel(status: string): string {
  const key = status.trim().toLowerCase();
  return robotStatusLabels[key] ?? (key || "未知");
}

function robotDisplayName(player: Pick<ClubRoomParticipant, "playerName" | "terminalNo" | "robotId">): string {
  return player.playerName || player.terminalNo || `机器人 ${player.robotId || ""}`;
}

function participantSeatText(player: Pick<ClubRoomParticipant, "seatNo" | "status" | "isRobot">): string {
  if (player.seatNo != null) return `座位 ${player.seatNo}`;
  const active = player.isRobot && ["seated", "playing", "paused"].includes(player.status.trim().toLowerCase());
  return active ? "在座" : "—";
}

function robotStatusTone(status: string): string {
  const key = status.trim().toLowerCase();
  if (key === "playing") return "is-playing";
  if (key === "seated") return "is-seated";
  if (key === "shortage" || key === "faulted" || key === "offline") return "is-danger";
  if (key === "paused" || key === "draining" || key === "entering") return "is-waiting";
  return "is-idle";
}

function robotNetClass(value: number): string {
  if (value > 0) return "room-score--win";
  if (value < 0) return "room-score--loss";
  return "room-score--draw";
}

function formatSignedPoints(value: number): string {
  if (value > 0) return `+${value.toLocaleString("zh-CN")}`;
  return value.toLocaleString("zh-CN");
}

function stringList(value: unknown): string[] {
  return Array.isArray(value) ? value.map(textValue) : [];
}

function nullableNumber(value: unknown): number | null {
  if (value == null || value === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function numberValue(value: unknown): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function textValue(value: unknown): string {
  return typeof value === "string" ? value : value == null ? "" : String(value);
}
