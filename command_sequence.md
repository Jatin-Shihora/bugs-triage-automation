python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# Mac/Linux
source .venv/bin/activate

pip install -r requirements.txt

# Verify all imports are OK
python -c "import langgraph, langchain, chromadb, sentence_transformers, fastapi; print('✅ All imports OK')"