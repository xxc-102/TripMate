# WorkBuddy 使用指南

先按[安装说明](installation.md)准备环境。在仓库根目录的 PowerShell 中运行以下命令，将项目位置告诉 WorkBuddy。变量只存目录路径，不要填写密钥。

```powershell
[Environment]::SetEnvironmentVariable("TRIPMATE_HOME", (Get-Location).Path, "User")
```

完全退出并重新启动 WorkBuddy，在技能管理中导入仓库的 tripmate-skill 文件夹，启用后新建对话。保留仓库与虚拟环境。移动仓库后重新设置变量。

试着说“请用 tripmate-skill 规划武汉去南京的五日游”。先确认基本行程，再确认日期、人数与交通预算、旅行偏好、外部服务。选择稍后再填会暂缓天气和机酒。需要支持 AskUserQuestion 的桌面会话。仅做离线校验时使用 check_only=true。

仅查机酒时明确说明出发地、目的地、起止日期、人数和往返方式并授权查询。查看 meituan_status 排查异常，不要发送令牌或原始日志。按需授权已核实的脚本，避免开启全局完全访问权限。
