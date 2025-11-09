#!/usr/bin/env python3
import requests
import urllib.parse
import os
import datetime
import math
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt

API_URL = "https://api-ip-chat.vercel.app/api/ipchat"
MAX_LINES = 28
AVG_CHAR_PER_LINE = 75
MAX_CHARS = 2400
MIN_CHUNK_CHARS = 50
OUTPUT_BASE = "/storage/emulated/0/XyzTools/ipchat/"
console = Console()

def load_text():
    console.print(Panel.fit("[bold cyan]Masukkan teks yang mau dijadikan gambar:[/bold cyan]", title="Input", border_style="blue"))
    text = Prompt.ask("Teks")
    lines = [ln.rstrip() for ln in text.replace("\r", "").split("\n")]
    clean = [] 
    blank = False
    for ln in lines:
        if ln.strip() == "":
            if not blank:
                clean.append("")
            blank = True
        else:
            clean.append(ln)
            blank = False
    return "\n".join(clean).strip()

def make_run_folder():
    os.makedirs(OUTPUT_BASE, exist_ok=True)
    return OUTPUT_BASE

def prepare_next_slice(full_text, start_idx, target_len):
    end_idx = min(start_idx + target_len, len(full_text))
    chunk = full_text[start_idx:end_idx]
    if end_idx < len(full_text):
        split_at = max(chunk.rfind("\n"), chunk.rfind(" "), chunk.rfind("."), chunk.rfind("!"), chunk.rfind("?"))
        if split_at > max(0, int(target_len * 0.5)):
            chunk = chunk[:split_at+1]
            end_idx = start_idx + len(chunk)
        else:
            end_idx = min(start_idx + target_len, len(full_text))
            chunk = full_text[start_idx:end_idx]
    return chunk, end_idx

def send_chunk_get_save(chunk_text, out_dir, index):
    encoded = urllib.parse.quote(chunk_text)
    url = f"{API_URL}?text={encoded}"
    now = datetime.datetime.now()
    day_time = now.strftime("%Y%m%d_%H%M%S")
    counter = index
    while True:
        file_name = f"img_{day_time}_{counter}.png"
        file_path = os.path.join(out_dir, file_name)
        if not os.path.exists(file_path):
            break
        counter += 1
    resp = requests.get(url, timeout=60)
    if resp.status_code == 200:
        with open(file_path, "wb") as f:
            f.write(resp.content)
        return {"ok": True, "path": file_path}
    else:
        try:
            j = resp.json()
        except Exception:
            j = None
        return {"ok": False, "status": resp.status_code, "json": j, "text": resp.text}

def smart_send(full_text, out_dir):
    total_len = len(full_text)
    ptr = 0
    file_index = 1
    progress = Progress(SpinnerColumn(), TextColumn("{task.description}"), BarColumn(), TimeElapsedColumn())
    task = progress.add_task("Mengirim...", total=None)
    console.print(Panel.fit("[bold cyan]XYZ IPCHAT GENERATOR - PROSES[/bold cyan]\nMembagi teks jadi beberapa gambar jika perlu", title="Status", border_style="blue"))
    saved_files = []
    with progress:
        while ptr < total_len:
            target = MAX_CHARS
            chunk, new_ptr_candidate = prepare_next_slice(full_text, ptr, target)
            attempt_loop_count = 0
            while True:
                attempt_loop_count += 1
                progress.update(task, description=f"[cyan]Batch {file_index} - mencoba kirim {len(chunk)} chars...")
                res = send_chunk_get_save(chunk, out_dir, file_index)
                if res["ok"]:
                    console.print(f"[green]✓[/green] Disimpan: {res['path']}")
                    saved_files.append(res['path'])
                    ptr += len(chunk)
                    file_index += 1
                    break
                if res.get("json") and isinstance(res["json"], dict):
                    info = res["json"].get("info") or {}
                    jumlah_baris = info.get("jumlah_baris")
                    batas = info.get("batas_maksimum") or MAX_LINES
                    if jumlah_baris:
                        try:
                            j = int(jumlah_baris)
                        except Exception:
                            j = None
                        if j:
                            overflow_lines = max(0, j - MAX_LINES)
                            reduce_chars = int(math.ceil(overflow_lines * AVG_CHAR_PER_LINE * 1.1))
                            new_len = max(MIN_CHUNK_CHARS, len(chunk) - reduce_chars)
                            if new_len >= len(chunk):
                                new_len = max(MIN_CHUNK_CHARS, len(chunk) - int(AVG_CHAR_PER_LINE))
                            chunk = chunk[:new_len]
                            split_at = max(chunk.rfind("\n"), chunk.rfind(" "), chunk.rfind("."), chunk.rfind("!"), chunk.rfind("?"))
                            if split_at > max(0, int(new_len * 0.4)):
                                chunk = chunk[:split_at+1]
                            if attempt_loop_count > 6:
                                chunk = chunk[:max(MIN_CHUNK_CHARS, len(chunk)//2)]
                            continue
                chunk = chunk[:max(MIN_CHUNK_CHARS, len(chunk)//2)]
                if len(chunk) < MIN_CHUNK_CHARS:
                    console.print(f"[red]Gagal mengirim batch {file_index}. Response: {res.get('status')}[/red]")
                    console.print(res.get("json") or res.get("text"))
                    return file_index - 1, saved_files
    return file_index - 1, saved_files

def main():
    text = load_text()
    if not text:
        console.print("[red]Teks kosong, bro. Masukin sesuatu dong![/red]")
        return
    out_dir = make_run_folder()
    console.print(f"[bold]Output folder:[/bold] {out_dir}\n")
    total_saved, saved_files = smart_send(text, out_dir)
    console.print()
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Total Gambar")
    table.add_column("Folder")
    table.add_row(str(total_saved), out_dir)
    console.print(table)
    console.print(Panel.fit(f"[bold green]Selesai[/bold green]\nTotal {total_saved} file dibuat.\nFolder: {out_dir}", title="Hasil", border_style="green"))
    if saved_files:
        console.print(Panel.fit("\n".join(f"[green]✓[/green] {f}" for f in saved_files), title="File yang Disimpan", border_style="green"))

if __name__ == "__main__":
    main()
