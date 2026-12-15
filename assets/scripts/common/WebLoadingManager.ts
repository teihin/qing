interface WebLoadingTask {
    id:string;
    title:string;
    detail:string;
    completed:number;
    total:number;
    determinate:boolean;
    errorMessage:string;
    retry:()=>void;
    delayTimer:any;
    startedAt:number;
}

/**
 * 网页专用的跨场景加载层。
 *
 * DOM 节点挂在 GameCanvas 外，不会随着 Cocos 场景销毁；Native 分支不会创建
 * 任何节点或计时器。百分比只来自 Cocos 的 completedCount / totalCount，进入
 * JSON 解析、Prefab 实例化和首帧阶段后改用不定进度，避免伪造 90%～99%。
 */
export default class WebLoadingManager {
    /** 网页加载层品牌图标（NG 徽标 208×208 webp，内联避免额外请求）。 */
    private static readonly ICON:string = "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";

    private static tasks:{[id:string]:WebLoadingTask} = {};
    private static nextTaskID:number = 1;
    private static overlay:HTMLElement = null;
    private static titleLabel:HTMLElement = null;
    private static detailLabel:HTMLElement = null;
    private static percentLabel:HTMLElement = null;
    private static progressFill:HTMLElement = null;
    private static retryButton:HTMLButtonElement = null;
    private static hideTimer:any = null;
    private static visible:boolean = false;

    public static isEnabled():boolean {
        return !cc.sys.isNative && cc.sys.isBrowser && typeof document !== "undefined";
    }

    public static begin(title:string = "正在加载游戏资源", detail:string = "正在准备所需内容…", delayMs:number = 150):string {
        if(!this.isEnabled())
            return "";

        this.ensureDOM();
        if(this.hideTimer != null)
        {
            clearTimeout(this.hideTimer);
            this.hideTimer = null;
        }

        let taskID = "qing-web-load-" + this.nextTaskID++;
        let task:WebLoadingTask = {
            id: taskID,
            title: title,
            detail: detail,
            completed: 0,
            total: 0,
            determinate: false,
            errorMessage: "",
            retry: null,
            delayTimer: null,
            startedAt: Date.now()
        };
        this.tasks[taskID] = task;
        task.delayTimer = setTimeout(()=>{
            if(this.tasks[taskID] == null)
                return;
            this.show();
            this.render();
        }, Math.max(0, delayMs));
        return taskID;
    }

    public static update(taskID:string, completedCount:number, totalCount:number, detail:string = ""):void {
        if(taskID == "")
            return;
        let task = this.tasks[taskID];
        if(task == null || task.errorMessage != "")
            return;

        task.completed = Math.max(0, Number(completedCount) || 0);
        task.total = Math.max(0, Number(totalCount) || 0);
        task.determinate = task.total > 0;
        if(detail != "")
            task.detail = detail;
        this.render();
    }

    /**
     * 用户主动打开的内容Prefab统一入口。Native仍使用原来的二参数loadRes；
     * Web才增加进度回调、失败重试和实例化阶段提示。
     */
    public static loadBlockingRes(url:string, title:string, completeCallback:(error:Error,resource:any)=>void):void {
        if(!this.isEnabled())
        {
            cc.loader.loadRes(url,completeCallback);
            return;
        }

        let taskID = this.begin(title || "正在加载界面内容","正在下载所需资源…",150);
        let retry = ()=>this.loadBlockingRes(url,title,completeCallback);
        cc.loader.loadRes(url,
            (completedCount:number,totalCount:number,item:any)=>{
                this.update(taskID,completedCount,totalCount,"正在下载所需资源…");
            },
            (error:Error,resource:any)=>{
                if(error)
                {
                    completeCallback(error,resource);
                    this.fail(taskID,"内容加载失败，请检查网络后重试",retry);
                    return;
                }

                this.setPreparing(taskID,"资源下载完成，正在生成内容…");
                try
                {
                    completeCallback(null,resource);
                    this.finishAfterFrame(taskID);
                }
                catch(callbackError)
                {
                    cc.error(callbackError);
                    this.fail(taskID,"内容生成失败，请重新加载",retry);
                }
            });
    }

    public static setPreparing(taskID:string, detail:string = "资源下载完成，正在打开界面…"):void {
        let task = this.tasks[taskID];
        if(task == null)
            return;
        task.determinate = false;
        task.detail = detail;
        this.render();
    }

    public static finishAfterFrame(taskID:string):void {
        if(taskID == "")
            return;
        if(typeof window !== "undefined" && window.requestAnimationFrame != null)
        {
            window.requestAnimationFrame(()=>{
                window.requestAnimationFrame(()=>this.finish(taskID));
            });
            return;
        }
        setTimeout(()=>this.finish(taskID), 50);
    }

    public static finish(taskID:string):void {
        this.removeTask(taskID);
        if(this.hasTasks())
        {
            this.render();
            return;
        }
        this.showCompleteThenHide();
    }

    public static cancel(taskID:string):void {
        this.removeTask(taskID);
        if(this.hasTasks())
        {
            this.render();
            return;
        }
        this.hideNow();
    }

    public static fail(taskID:string, message:string, retry:()=>void = null):void {
        let task = this.tasks[taskID];
        if(task == null)
            return;
        if(task.delayTimer != null)
        {
            clearTimeout(task.delayTimer);
            task.delayTimer = null;
        }
        task.errorMessage = message || "资源加载失败，请重试";
        task.retry = retry;
        task.determinate = false;
        this.show();
        this.render();
    }

    private static removeTask(taskID:string):void {
        let task = this.tasks[taskID];
        if(task == null)
            return;
        if(task.delayTimer != null)
            clearTimeout(task.delayTimer);
        delete this.tasks[taskID];
    }

    private static hasTasks():boolean {
        for(let key in this.tasks)
        {
            if(this.tasks.hasOwnProperty(key))
                return true;
        }
        return false;
    }

    private static currentTask():WebLoadingTask {
        let current:WebLoadingTask = null;
        for(let key in this.tasks)
        {
            if(!this.tasks.hasOwnProperty(key))
                continue;
            let task = this.tasks[key];
            if(current == null || (task.errorMessage != "" && current.errorMessage == "") ||
                (task.errorMessage == current.errorMessage && task.startedAt > current.startedAt))
                current = task;
        }
        return current;
    }

    private static ensureDOM():void {
        if(this.overlay != null || typeof document === "undefined")
            return;

        let old = document.getElementById("qing-web-loading");
        if(old != null)
            old.parentNode.removeChild(old);

        let style = document.createElement("style");
        style.id = "qing-web-loading-style";
        style.textContent = `#qing-web-loading{position:fixed;inset:0;z-index:2147483646;display:flex;align-items:center;justify-content:center;box-sizing:border-box;padding:24px;
background:radial-gradient(circle at 50% 30%,rgba(150,22,28,.60),rgba(46,7,10,.94) 40%,rgba(10,3,4,.99) 70%),radial-gradient(circle at 50% 118%,rgba(255,196,92,.20),rgba(0,0,0,0) 58%),linear-gradient(180deg,#0b0304,#050202);
font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;color:#fff1e0;opacity:0;visibility:hidden;transition:opacity .16s ease;pointer-events:auto;-webkit-user-select:none;user-select:none}
#qing-web-loading.qing-visible{opacity:1;visibility:visible}
#qing-web-loading .qing-card{position:relative;width:min(520px,84vw);padding:38px 34px 28px;box-sizing:border-box;text-align:center;border-radius:24px;
background:radial-gradient(circle at 50% 20%,rgba(255,172,96,.16),rgba(255,172,96,0) 48%),linear-gradient(168deg,rgba(132,25,30,.90) 0%,rgba(58,11,14,.93) 44%,rgba(18,5,6,.97) 100%);
border:1px solid rgba(255,208,122,.44);
box-shadow:0 26px 72px rgba(0,0,0,.70),0 0 0 1px rgba(0,0,0,.55),0 1px 0 rgba(255,226,164,.32) inset,0 0 64px rgba(168,28,28,.20)}
#qing-web-loading .qing-card::after{content:"";position:absolute;left:50%;top:-1px;width:60%;height:1px;transform:translateX(-50%);background:linear-gradient(90deg,transparent,rgba(255,230,172,.95),transparent)}
#qing-web-loading .qing-mark{width:108px;height:108px;margin:0 auto;border-radius:27px;background-size:cover;background-position:center;background-repeat:no-repeat;
border:1px solid rgba(255,214,132,.62);box-shadow:0 16px 38px rgba(0,0,0,.66),0 0 0 7px rgba(255,214,132,.06),0 0 44px rgba(255,150,70,.26),0 1px 0 rgba(255,240,205,.35) inset}
#qing-web-loading .qing-brand{margin-top:18px;font-family:Georgia,'Times New Roman',serif;font-size:26px;font-weight:700;letter-spacing:.34em;text-indent:.34em;
background:linear-gradient(180deg,#fffbf2 6%,#ffe7b0 34%,#f1c079 56%,#c98a2f 74%,#ffe9b8 96%);-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;
filter:drop-shadow(0 2px 4px rgba(0,0,0,.62)) drop-shadow(0 0 12px rgba(255,182,80,.26))}
#qing-web-loading .qing-rule{position:relative;width:190px;height:9px;margin:13px auto 0}
#qing-web-loading .qing-rule::before,#qing-web-loading .qing-rule::after{content:"";position:absolute;top:4px;width:78px;height:1px;background:linear-gradient(90deg,transparent,rgba(255,206,124,.78))}
#qing-web-loading .qing-rule::before{left:0}
#qing-web-loading .qing-rule::after{right:0;transform:scaleX(-1)}
#qing-web-loading .qing-rule i{position:absolute;left:50%;top:0;width:8px;height:8px;margin-left:-4px;transform:rotate(45deg);border:1px solid rgba(255,206,124,.85);background:rgba(126,22,24,.92)}
#qing-web-loading .qing-title{margin-top:15px;font-size:17px;font-weight:600;letter-spacing:.18em;color:#ffe9c8;text-shadow:0 1px 6px rgba(0,0,0,.6)}
#qing-web-loading .qing-detail{min-height:20px;margin-top:8px;font-size:13px;letter-spacing:.04em;color:rgba(255,224,198,.68)}
#qing-web-loading .qing-track{position:relative;height:10px;margin:24px auto 0;width:100%;overflow:hidden;border-radius:999px;
background:linear-gradient(180deg,rgba(0,0,0,.72),rgba(26,5,6,.9));border:1px solid rgba(255,206,124,.26);box-shadow:inset 0 2px 6px rgba(0,0,0,.72),0 0 0 1px rgba(0,0,0,.4)}
#qing-web-loading .qing-fill{height:100%;width:0;border-radius:inherit;background:linear-gradient(90deg,#b8781f,#f6c983 40%,#fff2d4 62%,#f0bd72 82%,#b8781f);
box-shadow:0 0 18px rgba(255,192,96,.85),0 0 6px rgba(255,226,170,.7),inset 0 1px 0 rgba(255,255,255,.65);transition:width .12s linear}
#qing-web-loading .qing-fill.qing-indeterminate{width:38%;animation:qing-web-loading-move 1.05s ease-in-out infinite;transition:none}
#qing-web-loading .qing-percent{height:24px;margin-top:10px;font-size:15px;font-variant-numeric:tabular-nums;letter-spacing:.1em;color:#ffd79a;text-shadow:0 0 12px rgba(255,170,70,.32)}
#qing-web-loading .qing-retry{display:none;margin:16px auto 0;padding:10px 34px;border-radius:999px;cursor:pointer;border:1px solid rgba(255,214,132,.70);
color:#fff0d4;font-size:15px;letter-spacing:.1em;outline:none;background:linear-gradient(180deg,rgba(156,34,32,.92),rgba(72,13,14,.96));
box-shadow:0 8px 22px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,220,150,.3)}
#qing-web-loading.qing-error .qing-retry{display:block}
#qing-web-loading.qing-error .qing-title{color:#ff9d86}
@keyframes qing-web-loading-move{0%{transform:translateX(-120%)}55%{transform:translateX(105%)}100%{transform:translateX(275%)}}
@media(max-height:520px){#qing-web-loading .qing-card{padding:24px 26px 20px}#qing-web-loading .qing-mark{width:74px;height:74px;border-radius:19px}
#qing-web-loading .qing-brand{margin-top:12px;font-size:20px}#qing-web-loading .qing-title{margin-top:10px;font-size:15px}#qing-web-loading .qing-track{margin-top:14px}}`;
        document.head.appendChild(style);

        let overlay = document.createElement("div");
        overlay.id = "qing-web-loading";
        overlay.innerHTML =
            '<div class="qing-card" role="status" aria-live="polite">' +
            '<div class="qing-mark"></div>' +
            '<div class="qing-brand">NG POKER</div>' +
            '<div class="qing-rule"><i></i></div>' +
            '<div class="qing-title"></div>' +
            '<div class="qing-detail"></div>' +
            '<div class="qing-track"><div class="qing-fill qing-indeterminate"></div></div>' +
            '<div class="qing-percent"></div>' +
            '<button class="qing-retry" type="button">重新加载</button>' +
            '</div>';
        (document.body || document.documentElement).appendChild(overlay);

        this.overlay = overlay;
        this.titleLabel = overlay.querySelector(".qing-title") as HTMLElement;
        this.detailLabel = overlay.querySelector(".qing-detail") as HTMLElement;
        this.percentLabel = overlay.querySelector(".qing-percent") as HTMLElement;
        this.progressFill = overlay.querySelector(".qing-fill") as HTMLElement;
        let mark = overlay.querySelector(".qing-mark") as HTMLElement;
        if(mark != null)
            mark.style.backgroundImage = "url('data:image/webp;base64," + WebLoadingManager.ICON + "')";
        this.retryButton = overlay.querySelector(".qing-retry") as HTMLButtonElement;
        this.retryButton.addEventListener("click", ()=>this.retryCurrentTask());
    }

    private static show():void {
        this.ensureDOM();
        if(this.overlay == null)
            return;
        this.visible = true;
        this.overlay.classList.add("qing-visible");
    }

    private static render():void {
        if(!this.visible || this.overlay == null)
            return;
        let current = this.currentTask();
        if(current == null)
            return;

        if(current.errorMessage != "")
        {
            this.overlay.classList.add("qing-error");
            this.titleLabel.textContent = "加载失败";
            this.detailLabel.textContent = current.errorMessage;
            this.percentLabel.textContent = "";
            this.progressFill.classList.add("qing-indeterminate");
            this.retryButton.textContent = current.retry == null ? "关闭" : "重新加载";
            return;
        }

        this.overlay.classList.remove("qing-error");
        this.titleLabel.textContent = current.title;
        this.detailLabel.textContent = current.detail;

        let completed = 0;
        let total = 0;
        let allDeterminate = true;
        for(let key in this.tasks)
        {
            if(!this.tasks.hasOwnProperty(key))
                continue;
            let task = this.tasks[key];
            if(!task.determinate || task.total <= 0)
            {
                allDeterminate = false;
                break;
            }
            completed += Math.min(task.completed, task.total);
            total += task.total;
        }

        if(allDeterminate && total > 0)
        {
            let percent = Math.max(0, Math.min(100, Math.floor(completed * 100 / total)));
            this.progressFill.classList.remove("qing-indeterminate");
            this.progressFill.style.width = percent + "%";
            this.percentLabel.textContent = percent + "%";
        }
        else
        {
            this.progressFill.style.width = "38%";
            this.progressFill.classList.add("qing-indeterminate");
            this.percentLabel.textContent = "";
        }
    }

    private static retryCurrentTask():void {
        let task = this.currentTask();
        if(task == null || task.errorMessage == "")
            return;
        let retry = task.retry;
        this.cancel(task.id);
        if(retry != null)
            setTimeout(()=>retry(), 0);
    }

    private static showCompleteThenHide():void {
        if(!this.visible || this.overlay == null)
            return;
        this.overlay.classList.remove("qing-error");
        this.titleLabel.textContent = "加载完成";
        this.detailLabel.textContent = "";
        this.progressFill.classList.remove("qing-indeterminate");
        this.progressFill.style.width = "100%";
        this.percentLabel.textContent = "100%";
        this.hideTimer = setTimeout(()=>{
            this.hideTimer = null;
            if(!this.hasTasks())
                this.hideNow();
        }, 180);
    }

    private static hideNow():void {
        if(this.hideTimer != null)
        {
            clearTimeout(this.hideTimer);
            this.hideTimer = null;
        }
        if(this.overlay != null)
        {
            this.overlay.classList.remove("qing-visible");
            this.overlay.classList.remove("qing-error");
        }
        this.visible = false;
    }
}
