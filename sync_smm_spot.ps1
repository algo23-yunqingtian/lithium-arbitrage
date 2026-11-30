# sync_smm_spot.ps1 — 每日「SMM 锂现货价」一键同步：读 转化成本(A-F) -> data/smm_spot.json -> git 提交推送
# 用法：  pwsh sync_smm_spot.ps1            (入库 + 提交 + 推送)
#         pwsh sync_smm_spot.ps1 -NoPush    (只入库 + 提交，不推送)
# 前置：  本机已 pip install openpyxl；仓库已配置好 git 远程(SSH) 凭据
param([switch]$NoPush)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repo

# --- S4U(无论是否登录)兼容：任务可能不加载用户配置文件，显式补环境 ---
$env:USERPROFILE = 'C:\Users\YAQH'
$env:HOME = 'C:\Users\YAQH'
$env:USERNAME = 'YAQH'
# python / git 均为用户目录安装，S4U 会话 PATH 可能缺失，用绝对路径兜底
$python = 'C:\Users\YAQH\AppData\Local\Programs\Python\Python312\python.exe'
$git = 'C:\Users\YAQH\AppData\Local\git\cmd\git.exe'
if (-not (Test-Path $python)) { Write-Host "!! python 未找到: $python" -ForegroundColor Red; exit 1 }
if (-not (Test-Path $git))    { Write-Host "!! git 未找到: $git" -ForegroundColor Red; exit 1 }

# [0] 确保 smm_fetch.exe 已编译（SMM DataPro 插件目录；缺则用 csc 编译源码）
$addin = 'D:\SMMDatapro\ProExcelAddIn'
$exe = Join-Path $addin 'smm_fetch.exe'
if (Test-Path $addin) {
  if (-not (Test-Path $exe)) {
    Write-Host '[0/4] 编译 smm_fetch.exe（SMM 插件抓取器）...' -ForegroundColor Cyan
    $csc = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    if (Test-Path $csc) {
      & $csc /nologo /out:$exe "/r:$addin\SMMUtils.dll" "/r:$addin\SMMProCommon.dll" "/r:$addin\Newtonsoft.Json.dll" /r:System.Data.dll (Join-Path $repo 'smm_fetch.cs')
      if ($LASTEXITCODE -ne 0) { Write-Host '!! 编译失败，将回退读 Excel' -ForegroundColor Yellow }
    }
  }
} else {
  Write-Host '[0/4] 未检测到 SMM DataPro 插件，将回退读 Excel' -ForegroundColor Yellow
}

Write-Host '[1/4] 抓取 SMM 锂现货价（smm_fetch.exe 直接抓取 / 兜底 Excel）并写入 data/smm_spot.json ...' -ForegroundColor Cyan
& $python sync_smm_spot.py
if ($LASTEXITCODE -ne 0) { Write-Host '!! 同步失败（检查 python/openpyxl/源文件）' -ForegroundColor Red; exit 1 }

& $git add data/smm_spot.json
$changed = & $git status --porcelain data/smm_spot.json
if ($changed) {
  Write-Host '[2/4] 有变更，git 提交 ...' -ForegroundColor Cyan
  $msg = 'smm_spot: 每日锂现货价更新 ' + (Get-Date -Format 'yyyy-MM-dd HH:mm')
  & $git commit -m $msg
  if ($LASTEXITCODE -ne 0) { Write-Host '!! 提交失败' -ForegroundColor Red; exit 1 }
} else {
  Write-Host '[2/4] 无变更（可能当天数据未出/重复），跳过提交' -ForegroundColor Yellow
}

if ($NoPush) { Write-Host '[-NoPush] 已跳过推送。' -ForegroundColor Yellow; exit 0 }
Write-Host '[3/4] git 推送 ...' -ForegroundColor Cyan
& $git push
if ($LASTEXITCODE -ne 0) { Write-Host '!! 推送失败（网络/凭据/远端锁定），数据已在本地 data/smm_spot.json' -ForegroundColor Red; exit 1 }
Write-Host '完成：SMM 锂现货价已同步到 GitHub（Pages 约1分钟生效）。' -ForegroundColor Green
