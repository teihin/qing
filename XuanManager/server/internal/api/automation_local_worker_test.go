package api

import (
	"fmt"
	"testing"
)

// 节点编号被占用（手工起过、后台重启后内存表为空、数据库里还在线）时不能再发同一个编号，
// 否则两个 agent 抢同一行 worker，心跳轮流把 max_robots 改成 20/10。
func TestNextLocalWorkerCodeSkipsReserved(t *testing.T) {
	reserved := map[string]bool{"srv-01": true, "srv-02": true, "srv-04": true}
	code, err := nextLocalWorkerCode(reserved)
	if err != nil {
		t.Fatalf("分配编号失败: %v", err)
	}
	if code != "srv-03" {
		t.Fatalf("应跳过被占用的编号，得到 %q", code)
	}
}

func TestNextLocalWorkerCodeExhausted(t *testing.T) {
	reserved := map[string]bool{}
	for i := 1; i <= 99; i++ {
		reserved[fmt.Sprintf("srv-%02d", i)] = true
	}
	if _, err := nextLocalWorkerCode(reserved); err == nil {
		t.Fatal("编号用满时应返回错误")
	}
}
