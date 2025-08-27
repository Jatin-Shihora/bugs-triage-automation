py -3.11 -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# Mac/Linux
source .venv/bin/activate

pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

pip install -r requirements.txt

# Verify all imports are OK
python -c "import langgraph, langchain, chromadb, sentence_transformers, fastapi; print('✅ All imports OK')"

# Delete pip cache in case getting an "There was an error checking the latest version of pip"
powershell: rm -r $env:LOCALAPPDATA\pip\cache\selfcheck\

osx-mac: rm -r ~/Library/Caches/pip/selfcheck/




# To get the directory structure:
function Show-Tree {
    param (
        [string]$Path = ".",
        [string]$Prefix = "",
        [string[]]$Exclude = @(".git", ".venv", "__pycache__", "node_modules")
    )

    Get-ChildItem -LiteralPath $Path | ForEach-Object {
        if ($_.Name -in $Exclude) { return }

        Write-Output "$Prefix|-- $($_.Name)"

        if ($_.PSIsContainer) {
            Show-Tree -Path $_.FullName -Prefix "$Prefix    " -Exclude $Exclude
        }
    }
}
Show-Tree


# Do a cpu/gpu check
Get-ComputerInfo | Select-Object CsName, WindowsVersion, OsArchitecture, CsNumberOfLogicalProcessors, CsTotalPhysicalMemory
Get-WmiObject Win32_VideoController | Format-Table Name, AdapterRAM

for mac/linux
lscpu        # CPU info
free -h      # RAM info
nvidia-smi   # GPU info (if NVIDIA)
