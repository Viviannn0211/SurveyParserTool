// Windows UI Automation for the Traditional Chinese SmartPLS 4.1 UI.
using System;
using System.IO;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Automation;
using Element = System.Windows.Automation.AutomationElement;

class SmartPlsDriver {
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr window);
    [DllImport("user32.dll")] static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] static extern void mouse_event(int flags,int x,int y,int data,IntPtr info);
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    static Element main;
    static int pid;
    static string stage;

    static Condition By(AutomationProperty key, object value) {
        return new PropertyCondition(key, value);
    }
    static Element Find(Element root, string name, ControlType kind = null) {
        Condition match = By(Element.NameProperty, name);
        if (kind != null) match = new AndCondition(match, By(Element.ControlTypeProperty, kind));
        return root.FindFirst(TreeScope.Descendants, match);
    }
    static Element Wait(string reason, Func<Element> locate, int seconds = 15) {
        stage = reason;
        Stopwatch time = Stopwatch.StartNew();
        do {
            try {
                Element found = locate();
                if (found != null) return found;
            } catch (ElementNotAvailableException) { }
            Thread.Sleep(300);
        } while (time.Elapsed.TotalSeconds < seconds);
        throw new TimeoutException("逾時");
    }
    static Element Need(Element root, string name, ControlType kind = null) {
        return Wait("找不到可用的「" + name + "」", () => {
            Element e = Find(root,name,kind);
            return e!=null && e.Current.IsEnabled ? e : null;
        });
    }
    static Element Popup(params string[] names) {
        return Wait("找不到選單 " + names[0], () => {
            foreach (Element w in Element.RootElement.FindAll(TreeScope.Children, By(Element.ProcessIdProperty,pid))) {
                foreach (string name in names) {
                    Element item = Find(w, name);
                    if (item != null && item.Current.IsEnabled && !item.Current.IsOffscreen) return item;
                }
            }
            return null;
        });
    }
    static Element Dialog(string title) {
        return Wait("找不到視窗 " + title, () => Element.RootElement.FindFirst(TreeScope.Children,
            new AndCondition(By(Element.ProcessIdProperty,pid), By(Element.NameProperty,title)))
            ?? Find(main,title,ControlType.Window));
    }
    static void Click(Element e, bool right=false, int times=1) {
        var r = e.Current.BoundingRectangle;
        if (r.IsEmpty || e.Current.IsOffscreen || !e.Current.IsEnabled)
            throw new Exception("控制項不可見或停用");
        var point = new System.Windows.Point(r.X+r.Width/2, r.Y+r.Height/2);
        if (!SetCursorPos((int)point.X,(int)point.Y)) throw new Exception("無法控制游標");
        Thread.Sleep(100);
        Element under = Element.FromPoint(point);
        while (under != null && !Element.Equals(under,e)) {
            if (under.Current.ProcessId != pid) throw new Exception("其他視窗遮住 SmartPLS");
            under = TreeWalker.RawViewWalker.GetParent(under);
        }
        if (under == null) throw new Exception("控制項位置改變");
        for (int i=0; i<times; i++) {
            mouse_event(right?8:2,0,0,0,IntPtr.Zero);
            mouse_event(right?16:4,0,0,0,IntPtr.Zero);
            Thread.Sleep(70);
        }
        Thread.Sleep(400);
    }
    static Element Project(string workspace,string project,string model) {
        Need(main, workspace, ControlType.Text);
        return Wait("請展開專案 " + project + " 並確認模型 " + model, () => {
            Element selected = null;
            foreach (Element e in main.FindAll(TreeScope.Descendants,new AndCondition(
                    By(Element.ControlTypeProperty,ControlType.TreeItem),By(Element.NameProperty,project)))) {
                if (Find(e,model,ControlType.TreeItem)==null) continue;
                if (selected!=null) throw new Exception("專案不唯一");
                selected=e;
            }
            return selected;
        });
    }
    static bool Shows(Element window,string value) {
        if (Find(window,value)!=null) return true;
        foreach (Element e in window.FindAll(TreeScope.Descendants,new OrCondition(
                 By(Element.ControlTypeProperty, ControlType.Edit),
                 By(Element.ControlTypeProperty, ControlType.ComboBox)))) {
            object pattern;
            if (e.TryGetCurrentPattern(ValuePattern.Pattern,out pattern)
                && ((ValuePattern)pattern).Current.Value==value) return true;
        }
        return false;
    }
    static void Analyze(string workspace,string project,string model,string path,string count) {
        stage="請開啟唯一的 SmartPLS 4 視窗並回到工作區首頁";
        var windows=Element.RootElement.FindAll(TreeScope.Children,By(Element.NameProperty,"SmartPLS 4"));
        if (windows.Count!=1) throw new Exception("無法定位主視窗");
        main=windows[0];
        pid=main.Current.ProcessId;
        if (!Process.GetProcessById(pid).ProcessName.Equals("smartpls",StringComparison.OrdinalIgnoreCase))
            throw new Exception("非 SmartPLS 程序");
        SetForegroundWindow(new IntPtr(main.Current.NativeWindowHandle));
        string stem=Path.GetFileNameWithoutExtension(path);
        string entry=stem+" ["+count+"]";
        Element tree=Project(workspace,project,model);
        Click(tree,true);
        Click(Popup("匯入資料檔"));
        Element picker=Dialog("請選擇檔案");
        Element edit=Wait("找不到檔案名稱欄",()=>picker.FindFirst(TreeScope.Descendants,
            new AndCondition(By(Element.ControlTypeProperty,ControlType.Edit),By(Element.AutomationIdProperty,"1148")))
            ?? Find(picker,"檔案名稱:",ControlType.Edit) ?? Find(picker,"檔案名稱(N):",ControlType.Edit));
        var value=(ValuePattern)edit.GetCurrentPattern(ValuePattern.Pattern);
        value.SetValue(path);
        if(value.Current.Value!=path) throw new Exception("檔名不符");
        Click(Wait("找不到開啟按鈕",()=>picker.FindFirst(TreeScope.Descendants,
            new AndCondition(By(Element.AutomationIdProperty,"1"),By(Element.ControlTypeProperty,ControlType.Button)))
            ?? Find(picker,"開啟(O)") ?? Find(picker,"開啟")));
        Element preview=Wait("找不到匯入 CSV 預覽",()=> {
            foreach (Element w in Element.RootElement.FindAll(TreeScope.Children,By(Element.ProcessIdProperty,pid))) {
                if (w.Current.Name.Contains("CSV") && Find(w,"匯入",ControlType.Button)!=null) return w;
            }
            return Find(main,"匯入CSV檔",ControlType.Window);
        });
        Wait("匯入預覽的專案或檔名不符",()=>Shows(preview,project)&&Shows(preview,stem)?preview:null);
        Click(Need(preview,"匯入",ControlType.Button));
        Need(main,stem,ControlType.Text);
        Click(Need(main,"後退",ControlType.Button));
        tree=Project(workspace,project,model);
        Need(tree,entry,ControlType.TreeItem);
        Click(Need(tree,model,ControlType.TreeItem),false,2);
        string title="PLS-SEM: "+model;
        Need(main,title,ControlType.Text);
        if (Find(main,stem,ControlType.Text)==null) {
            Click(Need(main,"搜尋資料集",ControlType.Button));
            Click(Popup(entry,entry.Remove(entry.IndexOf('_'),1)));
        }
        Need(main,stem,ControlType.Text);
        Need(main,title,ControlType.Text);
        Click(Need(main,"計算",ControlType.Button));
        const string algorithm="PLS-SEM演算法";
        Click(Popup(algorithm));
        Element settings=Dialog(algorithm);
        Element pathMode=Need(settings,"路徑",ControlType.RadioButton);
        stage="請確認路徑加權、標準化及預設原始權重";
        if (!((SelectionItemPattern)pathMode.GetCurrentPattern(SelectionItemPattern.Pattern)).Current.IsSelected
             || !Shows(settings,"標準化") || !Shows(settings,"預設")) throw new Exception("設定不符");
        Element check=Need(settings,"開啟報表",ControlType.CheckBox);
        var toggle=(TogglePattern)check.GetCurrentPattern(TogglePattern.Pattern);
        if (toggle.Current.ToggleState==ToggleState.Off) Click(check);
        if (toggle.Current.ToggleState!=ToggleState.On) throw new Exception("無法開啟報表");
        stage="核對計算前的模型與資料集";
        if (Find(main,stem,ControlType.Text)==null || Find(main,title,ControlType.Text)==null
            || Find(main,"Excel",ControlType.Button)!=null) throw new Exception("模型或資料集已變更");
        Click(Need(settings,"開始計算",ControlType.Button));
        Wait("未看到本次 PLS-SEM 演算法報告，請檢查 SmartPLS 提示",()=>
            Find(main,algorithm,ControlType.Text)!=null && Find(main,"Excel",ControlType.Button)!=null
            && Find(main,"HTML",ControlType.Button)!=null && Find(main,title,ControlType.Text)==null
            ? main : null, 90);
        Console.WriteLine("REPORT "+stem);
    }
    [MTAThread]
    static int Main(string[] args) {
        Console.OutputEncoding=new System.Text.UTF8Encoding(false);
        try {
            SetProcessDPIAware();
            Analyze(args[0],args[1],args[2],args[3],args[4]);
            return 0;
        } catch (Exception ex) {
            Console.Error.WriteLine(stage+"。"+ex.Message);
            return 1;
        }
    }
}
