# 环境变量模板（PowerShell）
# 复制到你的终端或按需取消注释；把占位符替换为真实值。
# 不要提交真实密钥；本仓库不包含任何默认 API Key。
# 修改用户环境变量后，需要重启 Orca 或重新打开面板/插件。

# --- OpenAI 兼容 gpt-image 路线 ---
$env:OPENAI_BASE_URL = 'https://your-openai-compatible.example/v1'
$env:OPENAI_API_KEY = '<YOUR_API_KEY>'

# --- 可选路径覆盖 ---
# $env:STUDIO_IMAGEGEN_CLI = Join-Path $env:USERPROFILE 'tools\imagegen\scripts\image_gen.py'
# $env:STUDIO_PYTHON = Join-Path $env:USERPROFILE 'python\python.exe'
# $env:STUDIO_OUTPUT_DIR = Join-Path $env:USERPROFILE 'Pictures\ImageStudio'

# --- 可选：Google Nano Banana / Antigravity CLI ---
# $env:STUDIO_AGY_BIN = Join-Path $env:USERPROFILE '.gemini\bin\agy.exe'
# $env:STUDIO_AGY_HOME = Join-Path $env:USERPROFILE '.gemini\antigravity-cli'

# --- 如需持久化到当前用户（取消注释后执行，并重启 Orca） ---
# [Environment]::SetEnvironmentVariable('OPENAI_BASE_URL', 'https://your-openai-compatible.example/v1', 'User')
# [Environment]::SetEnvironmentVariable('OPENAI_API_KEY', '<YOUR_API_KEY>', 'User')
