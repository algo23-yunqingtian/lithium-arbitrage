// smm_fetch.cs — 用 SMM DataPro 插件自身代码 + 登录 token 拉锂现货数据（转化成本 A-F 五指标）
// ===================================================================================
// 编译（Windows，需 .NET Framework 4.x + csc）：
//   csc /out:%ADDIN%\smm_fetch.exe /r:%ADDIN%\SMMUtils.dll /r:%ADDIN%\SMMProCommon.dll /r:%ADDIN%\Newtonsoft.Json.dll /r:System.Data.dll smm_fetch.cs
//   （%ADDIN% = D:\SMMDatapro\ProExcelAddIn；exe 必须放插件目录，其 ..\ProCache 才解析到 D:\SMMDatapro\ProCache）
//
// 输出 stdout（JSON）：{"rows":[[date,spread,lhCoarse,lhMicro,lc,ic],...]}
//   列序 = 配额顺序 j02818844(价差),s20000218(粗颗粒电氢),s20096726(微粉电氢),s20000222(电碳),s20021036(工碳)
//
// 用法: smm_fetch.exe [start] [end]   （默认近3个月；end 空=至今）
// 依赖: 本机已装 SMM DataPro 插件 + %APPDATA%\pro_addin\setting.ini 有 token（登录态）。
using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using Newtonsoft.Json;

class SmmFetch {
    static void Main(string[] args) {
        string start = args.Length > 0 ? args[0] : DateTime.Now.AddMonths(-3).ToString("yyyy-MM-dd");
        string end   = args.Length > 1 ? args[1] : "";
        try {
            string ini = File.ReadAllText(@"C:\Users\YAQH\AppData\Roaming\pro_addin\setting.ini");
            string token = Regex.Match(ini, @"^token=(.+)$", RegexOptions.Multiline).Groups[1].Value.Trim();
            if (token.Length < 50) { Console.Error.WriteLine("ERR: token missing"); Environment.ExitCode = 1; return; }
            var pd = new SMMProCommon.proData(token);
            var ids = new List<SMMProCommon.Entity.proReqQuotaIdMore>();
            foreach (var q in new[]{"j02818844","s20000218","s20096726","s20000222","s20021036"}) {
                var it = new SMMProCommon.Entity.proReqQuotaIdMore(); it.quotaId = q; ids.Add(it);
            }
            var res = pd.getQuotaData(ids, start, end, SMMUtils.sortType.NativeSort, SMMUtils.langString.zh_CN);
            var rows = new List<List<string>>();
            foreach (var row in res.Content) rows.Add(row);
            Console.WriteLine(JsonConvert.SerializeObject(new { rows }, Formatting.None));
        } catch (Exception e) {
            Console.Error.WriteLine("ERR: " + e.Message);
            Environment.ExitCode = 1;
        }
    }
}
