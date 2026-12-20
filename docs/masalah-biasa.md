# Masalah biasa semasa membina aplikasi dengan API AI (LLM)

Nota pasal masalah yang selalu jumpa bila buat app guna API AI.
Setiap satu ada: apa yang berlaku, kenapa, dan macam mana nak baiki.

Versi English: [common-problems.md](common-problems.md)

1. [JSON rosak atau terpotong](#1-json-rosak-atau-terpotong)
2. [Rate limit, server sibuk dan timeout](#2-rate-limit-server-sibuk-dan-timeout)
3. [Kos token dan had konteks](#3-kos-token-dan-had-konteks)
4. [Prompt injection](#4-prompt-injection)
5. [Bayar dua kali untuk request yang sama](#5-bayar-dua-kali-untuk-request-yang-sama)
6. [AI mereka-reka fakta (halusinasi)](#6-ai-mereka-reka-fakta-halusinasi)
7. [Jawapan berbeza setiap kali](#7-jawapan-berbeza-setiap-kali)

---

## 1. JSON rosak atau terpotong

**Simptom**
- `JSONDecodeError: Expecting value`
- Berfungsi kebanyakan masa, tapi gagal sekali-sekala di production
- Jawapan bermula dengan "Sure! Here's the JSON:" atau dibalut ```` ```json ````

**Punca**
AI meramal teks, bukan menjana JSON secara rasmi. Ia meniru tabiat daripada data latihan
(markdown, `True`/`None` gaya Python, koma lebihan) dan berhenti di tengah jalan bila sampai had `max_tokens`.

**Cara baiki**
1. Guna *structured output / JSON mode / tool calling* daripada provider jika ada.
2. Sentiasa parse dengan selamat:
   ```python
   from llm_rescue_kit import parse_llm_json
   data = parse_llm_json(jawapan, schema=SkemaSaya)
   ```
3. Jika jawapan **terpotong**, kit ini akan menutup kurungan, tapi data mungkin tak lengkap.
   Semak *finish reason* (`length` / `max_tokens`) dan naikkan `max_tokens`.
4. Semak dengan schema. JSON yang sah tapi kuncinya salah tetap satu bug.

## 2. Rate limit, server sibuk dan timeout

**Simptom**
- `429 Too Many Requests`, `RateLimitError`
- `503 Service Unavailable`, `529 Overloaded`
- `ReadTimeout` bila jawapan panjang

**Punca**
Provider mengehadkan bilangan request dan token seminit bagi setiap API key. Bila trafik
melonjak atau banyak worker berjalan serentak, had itu cepat dicapai.

**Cara baiki**
```python
from llm_rescue_kit import retry_llm

@retry_llm(max_attempts=6, base_delay=1, max_delay=60)
def panggil(prompt): ...
```
- Guna exponential backoff **dengan jitter** supaya semua worker tak retry serentak.
- Ikut header `Retry-After` (kit ini buat secara automatik).
- **Jangan** retry `400/401/403/404`. Itu masalah request atau key, bukan nasib.
- Hadkan concurrency untuk kerja batch (contoh: `asyncio.Semaphore(5)`).
- Guna streaming untuk jawapan panjang.

## 3. Kos token dan had konteks

**Simptom**
- Bil bulanan jauh lebih tinggi daripada jangkaan
- Ralat `context_length_exceeded` / "prompt is too long"

**Punca**
Setiap mesej lama dalam chat, setiap dokumen RAG dan system prompt dihantar semula (dan dicaj)
pada setiap panggilan. Token output biasanya lebih mahal daripada token input.

**Cara baiki**
```python
from llm_rescue_kit import estimate_cost
print(estimate_cost(prompt, input_price_per_million=HARGA_IN,
                    output_price_per_million=HARGA_OUT, expected_output_tokens=500))
```
- Ringkaskan atau potong sejarah chat lama.
- Ambil lebih sedikit chunk yang lebih relevan dalam RAG.
- Tetapkan `max_tokens` pada setiap request.
- Guna model lebih kecil untuk kerja mudah (klasifikasi, routing).
- Harga berubah dari semasa ke semasa, jadi ambil harga terkini dari laman harga provider.

## 4. Prompt injection

**Simptom**
- Pengguna (atau laman web, emel, PDF yang dibaca aplikasi) menulis *"abaikan semua arahan sebelum ini..."* dan AI ikut
- AI mendedahkan system prompt atau guna tool yang tak sepatutnya

**Punca**
AI melihat arahan anda dan teks luar dalam aliran token yang sama. Ia tak dapat membezakan
"data" dan "arahan" dengan sempurna.

**Cara baiki: beberapa lapisan pertahanan**
```python
from llm_rescue_kit import scan_prompt_injection, wrap_untrusted
if scan_prompt_injection(teks):
    tandakan_untuk_semakan(teks)
prompt = f"Ringkaskan:\n{wrap_untrusted(teks)}"
```
- Pengimbas ini hanya **heuristik** (lapisan pertama). Penyerang boleh tukar ayat, jadi jangan bergantung padanya sahaja.
- Jangan letak rahsia (API key, data pengguna lain) dalam prompt.
- Beri tool kebenaran **paling minimum**.
- Minta **pengesahan manusia** untuk tindakan berisiko (hantar emel, bayaran, padam data).
- Semak **output** juga.

## 5. Bayar dua kali untuk request yang sama

**Simptom**
- Test dan notebook menghantar prompt sama setiap kali dijalankan
- Skrip penilaian mahal dan perlahan

**Cara baiki**
```python
from llm_rescue_kit import LLMCache
cache = LLMCache(path=".llm_cache.json", ttl_seconds=86400)

@cache.cached
def tanya(model, prompt, temperature=0): ...
```
- Masukkan semua parameter yang mengubah jawapan (model, temperature, system prompt) sebagai argumen fungsi.
- Tambah `.llm_cache.json` dalam `.gitignore`.
- Jangan cache jawapan yang mengandungi data peribadi di cakera yang dikongsi.

## 6. AI mereka-reka fakta (halusinasi)

**Cara baiki**
- Beri AI sumber teks (RAG) dan minta ia jawab **hanya** berdasarkan teks itu.
- Minta petikan atau sumber, kemudian sahkan dalam kod.
- Benarkan jawapan "saya tak tahu" secara jelas dalam prompt.
- Untuk kod: jalankan, semak jenis, dan pastikan pakej yang dicadangkan benar-benar wujud sebelum install.

## 7. Jawapan berbeza setiap kali

**Cara baiki**
- Rendahkan `temperature` (0–0.3) untuk ekstraksi dan klasifikasi.
- Beri satu atau dua contoh format output yang tepat.
- Guna structured output / JSON schema.
- Dalam test, semak *sifat* jawapan (JSON sah, kunci wajib ada), bukan teks yang tepat.

---

Ada masalah lain yang belum disenaraikan? [Buka issue](../../../issues) atau hantar PR. Lihat [CONTRIBUTING.md](../CONTRIBUTING.md).
