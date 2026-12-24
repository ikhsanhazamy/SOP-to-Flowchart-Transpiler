from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import ollama

app = FastAPI()

# Membuka gerbang CORS agar file HTML lokal diizinkan mengirimkan data ke API ini
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class SOPInput(BaseModel):
    text: str

@app.post("/api/transpile")
def transpile_to_mermaid(data: SOPInput):
    # Instruksi ketat anti-halusinasi untuk menekan parse error
    system_prompt = """Anda adalah transpiler SOP ke Mermaid.js. 
    Tugas Anda mengekstrak teks prosedur menjadi sintaks flowchart graph TD.
    
    ATURAN MUTLAK:
    1. Gunakan HANYA huruf abjad tunggal (A, B, C, dst) sebagai ID Node.
    2. DILARANG KERAS menggunakan spasi pada ID Node pembuka.
    3. Format koneksi wajib: A[Teks langkah pertama] --> B[Teks langkah selanjutnya]
    4. HANYA keluarkan sintaks murni. JANGAN berikan teks pengantar, penutup, atau blok markdown (```)."""
    
    response = ollama.chat(model='llama3.1', messages=[
        {'role': 'system', 'content': system_prompt},
        {'role': 'user', 'content': data.text}
    ])
    
    # Pembersihan lapisan akhir untuk memastikan sintaks bersih dari markdown block
    raw_output = response['message']['content']
    clean_mermaid = raw_output.replace('```mermaid', '').replace('```', '').strip()
    
    return {"mermaid_syntax": clean_mermaid}