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
#qing-web-loading .qing-mark{width:108px;height:108px;margin:0 auto;border-radius:22px;background-size:cover;background-position:center;background-repeat:no-repeat;
border:1px solid rgba(255,255,255,.12);box-shadow:0 16px 38px rgba(0,0,0,.66),0 0 0 7px rgba(255,255,255,.04),0 0 30px rgba(230,20,26,.18)}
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
@media(max-height:520px){#qing-web-loading .qing-card{padding:24px 26px 20px}#qing-web-loading .qing-mark{width:74px;height:74px;border-radius:15px}
#qing-web-loading .qing-brand{margin-top:12px;font-size:20px}#qing-web-loading .qing-title{margin-top:10px;font-size:15px}#qing-web-loading .qing-track{margin-top:14px}}`;
        document.head.appendChild(style);

        let overlay = document.createElement("div");
        overlay.id = "qing-web-loading";
        overlay.innerHTML =
            '<div class="qing-card" role="status" aria-live="polite">' +
            '<div class="qing-mark"></div>' +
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
