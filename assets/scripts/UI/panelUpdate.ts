import UIPanelViewBase from "../common/UIPanelViewBase";
import UIManager from "../common/UIManager";
import GameDef, { ShowPanelMode, SERVER_IP, LOCAL_HOT_UPDATE } from "../common/GameDef";
import UIViewBase from "../common/UIViewBase";
import GameDataManager from "../GameDataManager";
import Debug from "../common/Debug";
import ConfigManager from "../logic/ConfigManager";
import ObjPoolManager from "../logic/ObjPoolManager";
import Tool from "../common/Tool";
import { isOfficialAndroidClient, CLIENT_INTEGRITY_MESSAGE } from "../logic/AppIntegrity";
import { HotUpdateSignatures, fetchRemoteSignatures, verifyDownloadedManifest, verifyDownloadedFileMd5, verifyInstalledHotUpdate } from "../logic/HotUpdateSecurity";

const {ccclass, property} = cc._decorator;

@ccclass
export default class panelUpdate extends UIPanelViewBase {

    @property(cc.Label)
    fileLabel : cc.Label = null;

    @property(cc.Label)
    byteLabel : cc.Label = null;

    @property(cc.Label)
    info: cc.Label = null;

    @property(cc.Node)
    fileProgressNode : cc.Node = null;

    @property(cc.Node)
    byteProgressNode : cc.Node = null;

    @property(cc.RawAsset)
    mainifestUrl: cc.RawAsset= null;

    @property(cc.Label)
    savepath:cc.Label = null;

    private fileProgressBar : cc.ProgressBar = null;
    private byteProgressBar : cc.ProgressBar = null;
    // 热更进度估算用的起点：首次进度回调时记录，用于算平均速度与剩余时间。
    private _progressStartAt: number = 0;
    private _progressStartBytes: number = 0;
    private _storagePath = "";
    private _am = null;
    private _updating = false;
    private _preparingUpdate = false;
    private _updateSignatures: HotUpdateSignatures = null;
    private _pendingManifestVerified = false;
    private _cacheResetScheduled = false;

    private nWebLoadCount = 1;
    private isWebLoginLoading = false;

    public startAnimate:dragonBones.ArmatureDisplay = null; //启动动画
    
     onLoad () {

        cc.debug.setDisplayStats(false);

        super.onLoad();

        // let nLastTime = Tool.GetConfigNumber("ggtime",0)

        // let nSpan = new Date().getTime() - nLastTime
        // Debug.Error("时间差:"+nSpan)
        // cc.sys.localStorage.setItem("ggtime",new Date().getTime())

        // if( nSpan>600000 && !cc.sys.isBrowser) //!cc.sys.isBrowser &&
        // {
        //     this.startAnimate = this.node.getChildByName("启动动画").getComponent(dragonBones.ArmatureDisplay);
        //     this.startAnimate.addEventListener(dragonBones.EventObject.COMPLETE,()=>{
        //         this.node.getChildByName("启动动画").active = false;            
        //         this.CheckLocalConfig();
        //         //初始化热更新
        //         this.initHotFix();
        //         if(cc.sys.isNative)
        //         {
        //             var searchPaths = jsb.fileUtils.getSearchPaths();
        //             console.log(searchPaths);
        //         }            
        //         console.log("加载updaste完成！！！");
        //     },this);
        //     this.startAnimate.playAnimation("newAnimation",1);
        // }
        // else
        // {
            this.node.getChildByName("启动动画").active = false;            
            this.CheckLocalConfig();
            //初始化热更新
            this.initHotFix();
            if(cc.sys.isNative)
            {
                var searchPaths = jsb.fileUtils.getSearchPaths();
                console.log(searchPaths);
            }            
            console.log("加载updaste完成！！！");
        //}








     }

     initHotFix()
     {
        if (!this.ensureOfficialClient())
            return;
        if (this._cacheResetScheduled)
            return;
        this.fileProgressBar = this.fileProgressNode.getComponent(cc.ProgressBar);
        this.byteProgressBar = this.byteProgressNode.getComponent(cc.ProgressBar);
        this.fileProgressBar.progress = 0;
        this.byteProgressBar.progress = 0;

        //初始化对象池
        //ObjPoolManager.getInstance().addObj2Pool('房间对象',60);

        
        if(!cc.sys.isNative)
        {
            console.log("不是NATIVE项目，跳过热更检查");
            this.LoadWebLogin();
            return;
        }
        this.UpdateWebConfig();
        

        this._storagePath = jsb.fileUtils.getWritablePath()+"Remote";
        console.log("本地缓存目录:"+this._storagePath);

        let real = cc.sys.localStorage.getItem("realPath");
        if(real === null || real === "")
            cc.sys.localStorage.setItem("realPath",this._storagePath);


        




        this._am = new jsb.AssetsManager('', this._storagePath, this.versionCompareHanle.bind(this));
        // 并发下载数：引擎默认 32，在 50Mbps 出口下会把单连接压到 200KB/s 以下，
        // 且频繁触发 TCP 慢启动，整体反而更慢。取 6 让每个连接能跑满，
        // 总吞吐通常提升 20-40%，同时不给源站造成尖峰。
        try
        {
            this._am.setMaxConcurrentTask(6);
        }
        catch(error)
        {
            Debug.Log("设置热更并发失败（忽略）:" + error);
        }
        let self = this;
		let self = this;
		// 每个下载完成的资源都按「已离线签名清单」里的 md5 校验；不一致返回 false 让引擎判失败，不应用该文件。
		this._am.setVerifyCallback(function(path, asset) {
			const expectedMD5 = asset != null && asset.md5 != null ? String(asset.md5) : "";
			const ok = verifyDownloadedFileMd5(String(path || ""), expectedMD5);
			const relativePath = asset != null && asset.path != null ? String(asset.path) : "";
			if (!ok) {
				self.info.string = "资源校验失败";
				console.error("[热更新] 资源 MD5 校验失败:" + relativePath);
				return false;
			}
			return true;
		});
        

        // Debug.Log("进入测试！~~~~~~~~~~~~");
        // let file = this._storagePath+"/project.manifest";
        // if(jsb.fileUtils.isFileExist(file))
        // {
        //     Debug.Log("找到文件:project");
        //     let strContent:string = jsb.fileUtils.getStringFromFile(file);
        //     Debug.Log(strContent);
        // }

        this.savepath.string = this._storagePath;
        

        //自动检测是否需要更新
        //this.checkUpdate();
     }

    // start () {
    //     super.start();
    // }

    // update (dt) {}

    onButtonClick(button:cc.Button)
    {
        console.log("点击事件1:"+button.node.name);
        if(button.node.name === "检查更新")
        {
            this.checkUpdate();
        }
        else if(button.node.name === "开始更新")
        {
            this.hotUpdate();
        }
        else if(button.node.name === "切换")
        {
            UIManager.getInstance().showPanel("panelLogin",ShowPanelMode.CloseOther,"",null);
        }
        else if(button.node.name == "重启")
        {
            cc.game.restart();
        }
        else if(button.node.name === "重试")
        {
            if(!cc.sys.isNative)
            {
                this.node.getChildByName("网络异常").active = false;
                this.LoadWebLogin();
                return;
            }
            this.checkUpdate();
            this.node.getChildByName("网络异常").active = false;
        }
        else if(button.node.name === "内网登陆")
        {
            //切换更新配置并重置           
            
            Debug.Log("开始切换到内网更新");
            let path = jsb.fileUtils.getWritablePath()+"Remote";
            let pro = path+"/project.manifest";
            if(!this.MotifyConfigFile(pro,SERVER_IP,LOCAL_HOT_UPDATE))
            {
                Debug.Log("写入文件失败！");
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,'失败');
                return;
            }   
            
            pro = path+"/version.manifest";
            this.MotifyConfigFile(pro,SERVER_IP,LOCAL_HOT_UPDATE);
    
            //cc.sys.localStorage.setItem("登陆模式","内网");
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,'内更新成功');
            this.scheduleOnce((dt)=>{
                console.log("游戏复位！");
                cc.game.restart();
            },0.3);
        }
        else if(button.node.name === "外网登陆")
        {
            //切换更新配置并重置
        
 
            Debug.Log("开始切换到外网更新");
            let path = jsb.fileUtils.getWritablePath()+"Remote";
            let pro = path+"/project.manifest";
            if(!this.MotifyConfigFile(pro,LOCAL_HOT_UPDATE,SERVER_IP))
            {
                return;
            }
            
            pro = path+"/version.manifest";
            this.MotifyConfigFile(pro,LOCAL_HOT_UPDATE,SERVER_IP) //ver可以不用必须替换
  
            //cc.sys.localStorage.setItem("登陆模式","外网");
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,'外更新成功');
            this.scheduleOnce((dt)=>{
                console.log("游戏复位！");
                cc.game.restart();
            },0.3);
        }
    }

    /**
     * Web构建的首个Cocos进度只覆盖启动场景。登录面板及其图片、字体等依赖
     * 会在场景启动后继续异步下载；先预加载并显示第二段进度，避免启动页被
     * 提前关闭后留下长时间黑屏。原生热更新不进入这里。
     */
    private LoadWebLogin()
    {
        if(this.isWebLoginLoading || !cc.isValid(this.node))
            return;

        this.isWebLoginLoading = true;
        this.fileProgressNode.active = false;
        this.byteProgressNode.active = true;
        this.byteProgressBar.progress = 0;
        // Prefab中的fileLabel实际位于当前可见的“大小进度”节点上方；
        // byteLabel属于已隐藏的“文件进度”节点，网页版百分比必须写到这里。
        if(this.fileLabel != null)
            this.fileLabel.string = "0%";
        if(this.info != null)
            this.info.string = "正在加载登录资源";

        cc.loader.loadRes("UI/panelLogin",
            (completedCount:number,totalCount:number,item:any)=>{
                if(!cc.isValid(this.node))
                    return;

                let progress = totalCount > 0 ? completedCount / totalCount : 0;
                progress = Math.max(0,Math.min(1,progress));
                this.byteProgressBar.progress = progress;
                if(this.fileLabel != null)
                    this.fileLabel.string = Math.floor(progress * 100) + "%";
            },
            (err,prefab)=>{
                this.isWebLoginLoading = false;
                if(!cc.isValid(this.node))
                    return;

                if(err)
                {
                    if(this.info != null)
                        this.info.string = "登录资源加载失败，请重试";
                    this.node.getChildByName("网络异常").active = true;
                    cc.error(err.message || err);
                    return;
                }

                this.byteProgressBar.progress = 1;
                if(this.fileLabel != null)
                    this.fileLabel.string = "100%";
                if(this.info != null)
                    this.info.string = "登录资源加载完成";

                // 资源已进入缓存，再打开面板时不会产生长时间的黑屏下载阶段。
                UIManager.getInstance().showPanel("panelLogin",ShowPanelMode.CloseOther,"",null);
            });
    }
    public MotifyConfigFile(file:string,src:string,des:string):boolean
    {   
        Debug.Log(file)
        if(jsb.fileUtils.isFileExist(file))
        {
            Debug.Log("找到文件:"+file);
            let strContent:string = jsb.fileUtils.getStringFromFile(file);
            //修改文件
            strContent = strContent.replace(RegExp(src,'g'),des);   
            let out = jsb.fileUtils.writeStringToFile(strContent,file);
            return out;
        }
        else
        {
            Debug.Log("没有找到:"+file);
            return false;
        }
    }
    //检查是否有更新文件，没有则在资源目录中复制一份
    public CheckLocalConfig(){
        if(!cc.sys.isNative)
            return;
        let path = jsb.fileUtils.getWritablePath()+"Remote";
        this._storagePath = path;
        let file = path+"/project.manifest";
        if(!jsb.fileUtils.isFileExist(file))
        {
            cc.loader.loadRes("project",(err,conf)=>{
                if(err)
                {
                    Debug.Log('加载资源project.manifest失败!!!')
                    cc.error(err.message || err);
                    return null;
                }
                let out = jsb.fileUtils.writeStringToFile(conf._nativeAsset,file);
            });
        }
        else
        {
            Debug.Error("更新文件project.manifest已存在!");
        }

        var verFile = path+"/version.manifest";
        if(!jsb.fileUtils.isFileExist(verFile))
        {
            Debug.Error("version.manifest不存在，自动创建");
            cc.loader.loadRes("version",(err,conf)=>{
                if(err)
                {
                    cc.error(err.message || err);
                    return null;
                }
                let out = jsb.fileUtils.writeStringToFile(conf._nativeAsset,verFile);
            });
        }
        else
        {
            Debug.Error("version.manifest已存在!");
        }

        //启动自检：把上次没下载完/写坏的热更文件从清单里剔除，
        //并把本地清单版本降一位，促使下次启动真正执行一次 update() 把它们补回来
        if(this.RepairIncompleteDownloads(path))
        {
            Debug.Error("启动自检发现未完成的热更文件，已安排重新下载");
        }

        let arrayAll:string[] = jsb.fileUtils.listFiles(path);
        for(var item of arrayAll)
        {
            Debug.Error(item);
        }
    }

    /**
     * 递归收集目录下的所有文件（目录项以 / 结尾）。
     */
    private CollectFiles(root:string,out:string[],depth:number){
        if(depth > 8 || out.length > 20000)
            return;
        let list:string[] = jsb.fileUtils.listFiles(root);
        for(let one of list)
        {
            if(one.indexOf("/./") >= 0 || one.indexOf("/../") >= 0)
                continue;
            if(one.lastIndexOf("/") === one.length - 1)
                this.CollectFiles(one,out,depth+1);
            else
                out.push(one);
        }
    }

    /**
     * 启动时自检热更目录，找出"没下完/写坏"的文件：
     * 1) 残留的 *.tmp 说明那次下载没有完成；
     * 2) 已经落地的文件如果大小与清单记录不符，说明内容不完整。
     * 命中后把这些文件从本地清单里剔除并删除坏文件，返回 true 让上层安排重新下载。
     * 否则本地清单会一直声称它已下载，引擎只能回落到安装包里的旧资源，
     * 而且再也不会补下（2026-09-16 启动背景图显示 8L 老图就是这个原因）。
     * 注意：project.manifest / version.manifest 的资源条目是自引用的
     * （清单里记的 size 是上一版清单的大小），核对时必须跳过，否则每次启动都会误判。
     */
    private RepairIncompleteDownloads(storagePath:string):boolean{
        // 自检绝不能影响启动：整个过程包在 try 里，任何异常都当作"没发现问题"
        try{
        if(!cc.sys.isNative)
            return false;
        if(!jsb.fileUtils.isFileExist(storagePath))
            return false;

        let files:string[] = [];
        this.CollectFiles(storagePath,files,0);
        if(files.length === 0)
            return false;

        // 需要同步修复的清单文件：<storage>/project.manifest 以及资源目录里的清单副本
        let manifestFiles:string[] = [storagePath+"/project.manifest"];
        for(let one of files)
        {
            if(one.lastIndexOf(".manifest") === one.length - 9)
                manifestFiles.push(one);
        }
        let manifests:any[] = [];
        let prefixLen = storagePath.length + 1;
        for(let one of manifestFiles)
        {
            if(!jsb.fileUtils.isFileExist(one))
                continue;
            let data:any = null;
            try{
                data = JSON.parse(jsb.fileUtils.getStringFromFile(one));
            }
            catch(e){
                // 清单文件本身没下完整：删掉，由 CheckLocalConfig 重新写一份
                Debug.Error("清单文件不完整，已删除待重建:"+one);
                jsb.fileUtils.removeFile(one);
                continue;
            }
            if(data === null || data === undefined || typeof data !== "object")
                continue;
            if(data.assets === null || data.assets === undefined || typeof data.assets !== "object")
                continue;
            manifests.push({ "path":one, "data":data });
        }
        if(manifests.length === 0)
            return false;

        let broken:string[] = [];
        for(let one of files)
        {
            let relative = one.substring(prefixLen);
            if(relative.lastIndexOf(".tmp") === relative.length - 4)
            {
                broken.push(relative.substring(0,relative.length-4));
                continue;
            }
            if(relative.lastIndexOf(".manifest") === relative.length - 9)
                continue;  // 清单是自引用的，不能按 size 核对
            let asset = manifests[0].data.assets[relative];
            if(asset === null || asset === undefined)
                continue;  // 不是热更文件（备份等），跳过
            if(asset.compressed) continue;  // 压缩资源落盘大小与清单不同，不参与核对
            if(jsb.fileUtils.getFileSize(one) !== asset.size)
                broken.push(relative);
        }
        if(broken.length === 0)
            return false;

        Debug.Error("热更文件不完整或校验失败，清理缓存并回退内置资源:" + JSON.stringify(broken));
        this.resetHotUpdateCache(storagePath);
        return true;
        }
        catch(e){
            Debug.Error("热更自检异常，已跳过:"+e);
            return false;
        }
    }

    //检查更新
    /** 官方签名门禁：改包/测试签名 APK 不执行热更，也不进入登录页。 */
    private ensureOfficialClient(): boolean
    {
        if (isOfficialAndroidClient())
            return true;
        if (this.info != null)
            this.info.string = CLIENT_INTEGRITY_MESSAGE;
        try
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,CLIENT_INTEGRITY_MESSAGE);
        }
        catch (error) { /* 面板不可用时至少保留提示文字 */ }
        return false;
    }

    private getLocalManifestUrl(): string
    {
        if(!this.mainifestUrl)
            return "";
        return (this.mainifestUrl as any).nativeUrl || (this.mainifestUrl as any).url || String(this.mainifestUrl);
    }

    checkUpdate()
    {
        if (!this.ensureOfficialClient())
            return;
        // 原生两端通用自愈：Remote 目录已经有热更资源，但 localStorage 里的搜索路径丢了
        // （历史循环热更时被 resetHotUpdateCache 清掉），启动就会一直跑 App 内置脚本，
        // 表现为“热更了但代码没变”。这里补写一次并重启，重启后就有路径了。
        if (cc.sys.isNative)
        {
            try
            {
                const remoteRoot = this._storagePath + "/";
                const hasRemoteManifest = jsb.fileUtils.isFileExist(this._storagePath + "/project.manifest");
                const saved = cc.sys.localStorage.getItem("HotUpdateSearchPaths");
                if (hasRemoteManifest && (saved == null || String(saved).indexOf("Remote") < 0))
                {
                    cc.sys.localStorage.setItem("HotUpdateSearchPaths", JSON.stringify([remoteRoot]));
                    // cc.game.restart 不会重建进程，原生搜索路径会保留；直接 concat 会让
                    // Remote 路径无限累加（实测几百条）。这里先去重再前置。
                    const existing = jsb.fileUtils.getSearchPaths() || [];
                    const deduped = existing.filter((one:string) => one !== remoteRoot);
                    jsb.fileUtils.setSearchPaths([remoteRoot].concat(deduped));
                    console.log("热更新搜索路径缺失，已补写并重启：" + remoteRoot);
                    this.scheduleOnce(() => { cc.game.restart(); }, 0.2);
                    return;
                }
            }
            catch (error)
            {
                console.log("热更新搜索路径自愈失败:" + error);
            }
        }
        if (this._cacheResetScheduled)
            return;
        console.log("开始检查更新");
        if(this._updating || this._preparingUpdate)
        {
            this.info.string = "检查更新中";
            console.log(this.info.string);
            return;
        }
        if (!this._updateSignatures)
        {
            this._preparingUpdate = true;
            this.info.string = "开始检查更新";
            this.prepareHotUpdateSignatures().then((ok) => {
                this._preparingUpdate = false;
                if (!ok) {
                    this.info.string = "连接异常";
                    console.log(this.info.string);
                    const net = this.node.getChildByName("网络异常");
                    if (net) net.active = true;
                    return;
                }
                this.beginEngineCheckUpdate();
            });
            return;
        }
        this.beginEngineCheckUpdate();
    }

    /** 先下载远端两份 manifest 的离线签名；清单内容稍后由原生层用内置公钥验签。 */
    private prepareHotUpdateSignatures(): Promise<boolean>
    {
        this._pendingManifestVerified = false;
        return new Promise<boolean>((resolve) => {
            fetchRemoteSignatures(this._storagePath + "/project.manifest", 8000).then((signatures) => {
                this._updateSignatures = signatures;
                resolve(true);
            }).catch((error) => {
                Debug.Error("热更新签名获取失败:" + error);
                resolve(false);
            });
        });
    }

    /** 下载完成后用原生层验证 project 清单与 version 清单的离线签名；未通过不得开始下载或应用更新。 */
    private verifyDownloadedProjectManifest(): boolean
    {
        this._pendingManifestVerified = false;
        if (!this._updateSignatures)
            return false;
        const tempDir = this._storagePath + "_temp";
        const projectOk = verifyDownloadedManifest(tempDir + "/project.manifest.temp", this._updateSignatures.manifestSignature);
        let versionOk = verifyDownloadedManifest(tempDir + "/version.manifest", this._updateSignatures.versionSignature);
        if (!versionOk)
        {
            // Cocos 2.4.13 在 NEW_VERSION_FOUND 前会调用 prepareUpdate() 清理 Remote_temp，
            // 会连同刚下载的 version.manifest 一起删掉，导致引擎回调时临时版本清单已不存在。
            // 使用 prepareHotUpdateSignatures 时预先取得的远端 version.manifest 原文落盘后复核离线签名。
            try
            {
                const versionText = this._updateSignatures.versionManifestText || "";
                if (versionText !== "" && jsb.fileUtils.writeStringToFile(versionText, tempDir + "/version.manifest"))
                    versionOk = verifyDownloadedManifest(tempDir + "/version.manifest", this._updateSignatures.versionSignature);
            }
            catch (error)
            {
                Debug.Error("热更新临时版本清单恢复失败:" + error);
            }
        }
        Debug.Log("热更新清单验签:" + (projectOk && versionOk ? "通过" : "失败") + " (project=" + projectOk + ",version=" + versionOk + ")");
        if (projectOk && versionOk)
        {
            this._pendingManifestVerified = true;
            return true;
        }
        return false;
    }

    /** 更新完成、写入搜索路径之前：保存签名并用原生层复核已安装的清单+脚本。 */
    private finalizeVerifiedHotUpdate(): boolean
    {
        if (!this._updateSignatures || !this._pendingManifestVerified)
            return false;
        try
        {
            const storage = this._storagePath;
            const okSig = jsb.fileUtils.writeStringToFile(this._updateSignatures.manifestSignature + "\n", storage + "/project.manifest.sig");
            const okVer = jsb.fileUtils.writeStringToFile(this._updateSignatures.versionSignature + "\n", storage + "/version.manifest.sig");
            if (!okSig || !okVer)
            {
                Debug.Error("保存热更新清单签名失败");
                return false;
            }
        }
        catch(error)
        {
            Debug.Error("保存热更新清单签名异常:" + error);
            return false;
        }
        const ok = verifyInstalledHotUpdate();
        Debug.Log("热更新安装后完整性校验:" + (ok ? "通过" : "失败"));
        return ok;
    }

    /** 缓存损坏/被篡改/基础包升级：清空 Remote 缓存与路径记录，重启使用 APK 内置资源。 */
    private resetHotUpdateCache(storagePath: string)
    {
        this._cacheResetScheduled = true;
        try { this.DeleteAllFiles(storagePath); } catch(error) { Debug.Error("清理热更缓存失败:" + error); }
        try { if (jsb.fileUtils.isDirectoryExist(storagePath + "_temp")) this.DeleteAllFiles(storagePath + "_temp"); } catch(error) { }
        try { cc.sys.localStorage.removeItem("HotUpdateSearchPaths"); } catch(error) { }
        try { cc.sys.localStorage.removeItem("tempver"); } catch(error) { }
        try
        {
            this.scheduleOnce(() => {
                console.log("热更新缓存已失效，重启使用内置资源");
                cc.game.restart();
            }, 0.3);
        }
        catch(error) { cc.game.restart(); }
    }

    private beginEngineCheckUpdate()
    {
        if (this._cacheResetScheduled || !this._am)
            return;
        this.info.string = "开始检查更新";
        //读取本地配置
        if ( this._am.getState() == jsb.AssetsManager.State.UNINITED){
            let url = this.getLocalManifestUrl();
            cc.log("mainifestUrl : " + url);
            this._am.loadLocalManifest(url);
        }

        if ( !this._am.getLocalManifest() || !this._am.getLocalManifest().isLoaded()){
            this.info.string = "解析本地 manifest 文件失败!";
            console.log(this.info.string);
            return;
        }

        //缓存本地版本号
        GameDataManager.getInstance().strLocalVertion = this._am.getLocalManifest().getVersion();
        this.node.getChildByName("ver").getComponent(cc.Label).string = GameDataManager.getInstance().strLocalVertion;

        this._updating = true;
        this._am.setEventCallback(this.checkCb.bind(this));
        this._am.checkUpdate();
    }

    //开始更新
    hotUpdate( ){
        if (!this.ensureOfficialClient())
            return;
        if (!this._updateSignatures || !this._pendingManifestVerified)
        {
            this.info.string = "连接异常";
            return;
        }
        // 每次开始更新都重置估算起点，避免沿用上一次的进度导致剩余时间算错。
        this._progressStartAt = 0;
        this._progressStartBytes = 0;
        if ( this._am && !this._updating ){
            this._am.setEventCallback(this.updateCb.bind(this));    
            if ( this._am.getState() === jsb.AssetsManager.State.UNINITED){    
                this._am.loadLocalManifest(this.getLocalManifestUrl());
            }    
            //this._updating = true;    
            this._am.update();    
        }    
    }
    //更新回调
    private updateCb( event ){
        var needRestart = false;
        var failed = false;
        cc.log( `--update cb code : ${event.getEventCode()}`)
        let bNeedReUpdate = false;
        switch (event.getEventCode())
        {
            case jsb.EventAssetsManager.ERROR_NO_LOCAL_MANIFEST:
                this.info.string = '没找到本地mainfast文件';
                console.log(this.info.string);
                failed = true;
                bNeedReUpdate = true;
                break;
            case jsb.EventAssetsManager.UPDATE_PROGRESSION:
                this.byteProgressBar.progress = event.getPercent();
                this.fileProgressBar.progress = event.getPercentByFile();
                this.fileLabel.string = event.getDownloadedFiles() + ' / ' + event.getTotalFiles();
                this.byteLabel.string = this.formatBytes(event.getDownloadedBytes()) + ' / ' + this.formatBytes(event.getTotalBytes());
                // 首次下载量较大时，给出剩余时间，避免玩家以为卡死。
                this.info.string = this.buildProgressText(event.getDownloadedBytes(), event.getTotalBytes());
                console.log(this.info.string);
                break;
            case jsb.EventAssetsManager.ERROR_DOWNLOAD_MANIFEST:
            case jsb.EventAssetsManager.ERROR_PARSE_MANIFEST:
                this.info.string = '下载mainfest文件失败！';
                console.log(this.info.string);
                failed = true;
                bNeedReUpdate = true;
                break;
            case jsb.EventAssetsManager.ALREADY_UP_TO_DATE:
                this.info.string = '已经是最新版本！';
                console.log(this.info.string);
                failed = true;
                break;
            case jsb.EventAssetsManager.UPDATE_FINISHED:
                this.info.string = '更新完成！' + event.getMessage();
                console.log(this.info.string+"@@@@"+event.getTotalFiles());
                needRestart = true;
                break;
            case jsb.EventAssetsManager.UPDATE_FAILED:
                this.info.string = '更新失败! ' + event.getMessage();
                console.log(this.info.string);
                this._updating = false;
                bNeedReUpdate = true;
                break;
            case jsb.EventAssetsManager.ERROR_UPDATING:
                this.info.string = 'Asset update error: ' + event.getAssetId() + ', ' + event.getMessage();
                console.log(this.info.string);
                bNeedReUpdate = true;
                break;
            case jsb.EventAssetsManager.ERROR_DECOMPRESS:
                this.info.string = event.getMessage();
                console.log(this.info.string);
                bNeedReUpdate = true;
                break;
            default:
                break;
        }
        if (failed) {
            this._am.setEventCallback(null);
            this._updating = false;
        }
        if (needRestart) {
            if (!this.finalizeVerifiedHotUpdate()) {
                this._am.setEventCallback(null);
                this._updating = false;
                this.info.string = "连接异常";
                console.log(this.info.string);
                this._updateSignatures = null;
                this._pendingManifestVerified = false;
                this.resetHotUpdateCache(this._storagePath);
                return;
            }
            this._am.setEventCallback(null);
            // Prepend the manifest's search path
            var searchPaths = jsb.fileUtils.getSearchPaths();
            var newPaths = this._am.getLocalManifest().getSearchPaths();
            Debug.Log("old:"+JSON.stringify(searchPaths));
            Debug.Log("add"+JSON.stringify(newPaths));


            //删除已经存在的PATH
            for(let i=(newPaths.length-1);i>=0;i--)
            {
                for(let j=0;j<searchPaths.length;j++)
                {
                    if(newPaths[i] === searchPaths[j])
                    {
                        console.log("存在删除:"+newPaths[i]);
                        newPaths.splice(i,1);
                        break;   
                    }
                }   
            }  
            Array.prototype.unshift.apply(searchPaths, newPaths);
            console.log("new:"+JSON.stringify(searchPaths)); 
            cc.sys.localStorage.setItem('HotUpdateSearchPaths', JSON.stringify(searchPaths));
            jsb.fileUtils.setSearchPaths(searchPaths);
            console.log("更新到新的PATH:"+searchPaths);
            this.byteProgressBar.progress = 1;
            this.fileProgressBar.progress = 1;
            this.fileLabel.string = "";
            this.byteLabel.string = "";


            Debug.Log("当前local版本:"+GameDataManager.getInstance().strLocalVertion);
            Debug.Log("当前Remote版本:"+GameDataManager.getInstance().strRemoteVertion);

            //更新完毕，记录下CACH中的版本号
            cc.sys.localStorage.setItem("tempver",GameDataManager.getInstance().strRemoteVertion)

            Debug.Log("????????????");  
 
           this.scheduleOnce((dt)=>{
               console.log("热更新完成，执行 Cocos 官方重启流程 v2");
               cc.game.restart();
           },0.3);
        }
        if(bNeedReUpdate)
        {
            Debug.Log("需要再次检车2222！！！！");
            //this.checkUpdate();
            this.node.getChildByName("网络异常").active = true;
        }
        else
        {
            Debug.Log("不需要继续检查！！");
            this.node.getChildByName("网络异常").active = false;
        }

    }


    //版本比较
    private versionCompareHanle( versionA : string , versionB : string ){

        GameDataManager.getInstance().strLocalVertion = versionA;

        Debug.Log(`JS Custom Version Compare : version A is ${versionA} , version B is ${versionB}`);
        let vA = versionA.split('.');
        let vB = versionB.split('.');
        Debug.Log(`version A ${vA} , version B ${vB}`);
        for( let i = 0 ; i < vA.length && i < vB.length ; ++i ){
            let a = parseInt(vA[i]);
            let b = parseInt(vB[i]);
            if ( a === b ){
                continue;
            }
            else{
                return a - b;
            }
        }
        if ( vB.length > vA.length){
            return -1;
        }
        return 0;        
    }
    //检测更新回调
    checkCb( event ){
        let needRestart = false;    
        let failed = false;    
        let bNeedReUpdate = false;
        cc.log(`checkCb event code : ${event.getEventCode()}`);    
                if (event.getEventCode() === jsb.EventAssetsManager.NEW_VERSION_FOUND) {
            if (!this.verifyDownloadedProjectManifest()) {
                this.info.string = "连接异常";
                console.log(this.info.string);
                this._am.setEventCallback(null);
                this._updating = false;
                this._updateSignatures = null;
                this._pendingManifestVerified = false;
                // 引擎内存里仍是未通过验签的远端清单，直接清缓存并重启回退内置资源，避免后续“开始更新”复用该清单。
                this.resetHotUpdateCache(this._storagePath);
                return;
            }
        }
switch (event.getEventCode())    
        {    
            case jsb.EventAssetsManager.ERROR_NO_LOCAL_MANIFEST:    
                this.info.string = "未找到本地mainfest配置文件!";    
                console.log(this.info.string);
                break;    
            case jsb.EventAssetsManager.ERROR_DOWNLOAD_MANIFEST:    
            case jsb.EventAssetsManager.ERROR_PARSE_MANIFEST:    
                this.info.string = "下载mainfest文件失败";    
                console.log(this.info.string);
                bNeedReUpdate = true;
                break;    
            case jsb.EventAssetsManager.ALREADY_UP_TO_DATE:    
                this.info.string = "当前已经是最新版本！";    
                console.log(this.info.string);

                break;    
            case jsb.EventAssetsManager.NEW_VERSION_FOUND:    
                this.info.string = '发现新版本，准备更新';    
                console.log(this.info.string);
                //this.checkBtn.active = false;    
                this.fileProgressBar.progress = 0;    
                this.byteProgressBar.progress = 0;    
                break;    
            default:    
                return;    
        }  
        this._am.setEventCallback(null);    
        this._updating = false;   

        if(event.getEventCode() === jsb.EventAssetsManager.NEW_VERSION_FOUND)
        {
            //更新方式检测，大版本更新需要重新下载，小版本直接更新
            let local:string = this._am.getLocalManifest().getVersion();
            let remote:string = this._am.getRemoteManifest().getVersion()

            GameDataManager.getInstance().strRemoteVertion = remote;

            let vL = local.split('.');
            let vR = remote.split('.');
            let bNeedFoucrUpdate = false;
            if(vL[0]<vR[0])
            {
                bNeedFoucrUpdate = true;
            }
            else if(vL[0] === vR[0])
            {
                if(vL[1]<vR[1])
                {
                    bNeedFoucrUpdate = true;
                }
            }
            if(bNeedFoucrUpdate) //需要强制更新
            {
                UIManager.getInstance().showPanel("panelVertion",ShowPanelMode.Cover);
            }
            else
            {
                //开始启动自动更新
                this.hotUpdate();
            }


        }
        else if(event.getEventCode() === jsb.EventAssetsManager.ALREADY_UP_TO_DATE)
        {
            //检测缓存版本是不是低于安装版本
            let tempver:string = cc.sys.localStorage.getItem("tempver");
            let local:string = this._am.getLocalManifest().getVersion();


            Debug.Log("开始获取列表:temp:"+tempver +" local:"+local);

            if(tempver === null || tempver === "") //首次安装，没有旧热更新缓存
            {
                Debug.Log("首次安装，记录当前版本并进入登录页");
                cc.sys.localStorage.setItem("tempver",local);
                UIManager.getInstance().showPanel("panelLogin",ShowPanelMode.CloseOther);
            }
            else if(tempver != local) //缓存过旧，需要清除后重启
            {
                Debug.Log("缓存版本过旧，需要删除！");
                this.DeleteAllFiles(this._storagePath);
                //复位老版本号
                cc.sys.localStorage.setItem("tempver",local);

                //重启游戏
                this.scheduleOnce((dt)=>{
                    console.log("游戏复位11！");
                    cc.game.restart();
                },0.3);
            }
            else
            {
                this.ShowAllFiles(this._storagePath);
                //切换到登陆页面
                UIManager.getInstance().showPanel("panelLogin",ShowPanelMode.CloseOther);
            }            
        }
        if(bNeedReUpdate)
        {
            Debug.Log("a需要再次检车1111！！！！");
            //this.checkUpdate();
            this.node.getChildByName("网络异常").active = true;
        }
        else
        {
            Debug.Log("不需要继续检查！！");
            this.node.getChildByName("网络异常").active = false;
        }
    }

    public DeleteAllFiles(strPath:string)
    {
        let arrayAll:string[] = jsb.fileUtils.listFiles(strPath);
        for(let one of arrayAll)
        {
            if(one.indexOf("../")>=0 || one.indexOf("./")>=0)
            {
                Debug.Log("跳过:"+one);
                continue;
            }
            if(one.lastIndexOf("/") == one.length-1)
            {
                Debug.Log("目录:"+one);
                this.DeleteAllFiles(one);
            }
            else
            {
                Debug.Log("删除:"+one);
                jsb.fileUtils.removeFile(one);
            }
        }
    }

    public ShowAllFiles(strPath:string)
    {
        let arrayAll:string[] = jsb.fileUtils.listFiles(strPath);
        for(let one of arrayAll)
        {
            if(one.indexOf("../")>=0 || one.indexOf("./")>=0)
            {
                Debug.Log("跳过:"+one);
                continue;
            }
            if(one.lastIndexOf("/") == one.length-1)
            {
                Debug.Log("目录:"+one);
                this.ShowAllFiles(one);
            }
            else
            {
                Debug.Log("文件:"+one);
            }
        }
    }

    public UpdateWebConfig()
    {
        if(this.info != null)
            this.info.string = "开始同步服务器."+this.nWebLoadCount++;


        //解析更新配置

        this.scheduleOnce(()=>{
            ConfigManager.getInstance().ios_down_url = ""; 
            ConfigManager.getInstance().android_down_url = "";
            
            
            //解析游戏配置
            ConfigManager.getInstance().enalbe_gps = "True";
            ConfigManager.getInstance().resetPwdUrl = "";
            if(!cc.sys.isNative)
            {
                console.log("不是NATIVE项目，跳过热更检查");
                UIManager.getInstance().showPanel("panelLogin",ShowPanelMode.CloseOther,"",null);
                return;
            }
            else
            {
                this.checkUpdate()
            }
        },0.5)






        // //跳过检测原创配置
        // if(!cc.sys.isNative)
        // {
        //     console.log("不是NATIVE项目，跳过热更检查");
        //     UIManager.getInstance().showPanel("panelLogin",ShowPanelMode.CloseOther,"",null);
        //     return;
        // }
        // else
        // {
        //     this.checkUpdate()
        // }


        // //获取网络配置文件
        // let web = new XMLHttpRequest();
        // web.onreadystatechange = (event)=>{
        //     if (web.readyState == 4 && (web.status >= 200 && web.status < 400)) {
        //         var response = web.responseText;
        //         //解析服务器配置
        //         let json = JSON.parse(web.responseText);
        //         Debug.Log(web.responseText);
                
        //         let updateApp = json["updateApp"];
        //         //解析更新配置
        //         for(let i=0;i<updateApp.length;i++)
        //         {
        //             let one = updateApp[i];
        //             if(one["channelName"] == "iOS-AppStore")
        //             {
        //                 ConfigManager.getInstance().ios_down_url = one["url"];
        //             }
        //             else if(one["channelName"] == "android")
        //             {
        //                 ConfigManager.getInstance().android_down_url = one["url"];
        //             }
        //         }
        //         //解析游戏配置
        //         let gameConfig = json["gameConfig"];
        //         ConfigManager.getInstance().enalbe_gps = gameConfig["enable_gps"];
        //         ConfigManager.getInstance().resetPwdUrl = gameConfig["pwd_url"];
        //         //解析权限配置
        //         let levelConfig = json["levelConfig"];

        //         if(!cc.sys.isNative)
        //         {
        //             console.log("不是NATIVE项目，跳过热更检查");
        //             UIManager.getInstance().showPanel("panelLogin",ShowPanelMode.CloseOther,"",null);
        //             return;
        //         }
        //         else
        //         {
        //             this.checkUpdate()
        //         }

                
        //     }
        //     else
        //     {

        //     }
        //     console.log("WEB状态->readyState:"+web.readyState+" status:"+web.status);
        //     console.log("WEB返回22:"+web.responseText);           
        //    // this.checkUpdate()
        // };
        // web.onerror = (event1:ProgressEvent<EventTarget>)=>{
        //     console.log(event1);
        //     console.log("WEB状态->readyState:"+web.readyState+" status:"+web.status);
        //     console.log("WEB返回1:"+web.responseText); 

        //     this.scheduleOnce(()=>{
        //         this.UpdateWebConfig();
        //     },3);
              
        // };
        // web.ontimeout = (event)=>{
        //     console.log(event);
        //     console.log("1WEB状态->readyState:"+web.readyState+" status:"+web.status);
        //     console.log("1WEB返回:"+web.responseText);   
        //     this.scheduleOnce(()=>{
        //         this.UpdateWebConfig();
        //     },3);
        // };
        // let random = new Date().getTime();
        // let strUrl = "http://" + WEB_IP + ":" + WEB_PORT + "/"+ "server/game.config?v=" + random; 
        // console.log(strUrl);
        // web.open("GET",strUrl);
        // web.send();
    }


    /** 字节数转成易读单位，热更界面用。 */
    private formatBytes(value: number): string
    {
        if(value == null || value < 0)
            return "0 B";
        if(value < 1024)
            return Math.floor(value) + " B";
        if(value < 1024 * 1024)
            return (value / 1024).toFixed(0) + " KB";
        return (value / 1024 / 1024).toFixed(1) + " MB";
    }

    /**
     * 组装进度文案：百分比 + 已下载/总量 + 预计剩余时间。
     * 速度用本次热更的平均值估算，样本太少时不显示剩余时间，避免乱跳。
     */
    private buildProgressText(done: number, total: number): string
    {
        if(total <= 0)
            return "正在下载更新…";
        const now = Date.now();
        if(this._progressStartAt === 0)
        {
            this._progressStartAt = now;
            this._progressStartBytes = done;
        }
        const percent = Math.min(100, Math.floor(done * 100 / total));
        let text = `下载中 ${percent}%  ${this.formatBytes(done)} / ${this.formatBytes(total)}`;
        const elapsed = (now - this._progressStartAt) / 1000;
        const gained = done - this._progressStartBytes;
        // 至少 2 秒、1MB 以上的样本才估算，避免开头抖动导致剩余时间乱跳。
        if(elapsed >= 2 && gained > 1024 * 1024 && done < total)
        {
            const speed = gained / elapsed;
            const remain = (total - done) / speed;
            if(isFinite(remain) && remain > 0 && remain < 3600)
                text += `  预计剩余 ${Math.ceil(remain)} 秒`;
        }
        return text;
    }
}
