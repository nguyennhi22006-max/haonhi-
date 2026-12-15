import os
import anthropic
import time
import base64
from dotenv import load_dotenv , find_dotenv
from pathlib import Path


load_dotenv(find_dotenv())
client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
MODEL = "claude-sonnet-5-5"
PRICE_IN = 2.00
PRICE_OUT = 10.00
total_cost = 0.00
MAX_COST = 0.20
SYSTEM_PROMPT = (
    "Ban la tro ly thien van cho sinh vien nganh ky thuat vu tru. "
    "Tra loi de hieu, ngan gon, khong dai qua 3 den 4 cau, co so lieu cu the khi phu hop. "
    "Neu khong chac chan hoac so lieu co the da cu, hay noi ro. "
    "Chi tra loi cau hoi ve ky thuat vu tru, thien van va vat ly. "
    "Neu cau hoi nam ngoai pham vi nay, tu choi lich su trong 1-2 cau. "
    "Duoc phep tra loi ve AI, lap trinh va toan hoc khi chung ap dung vao vu tru hoac thien van. "
    "Rieng khi nguoi xin code, duoc phep dai hon nhung chi dua code can thiet va giai thich ngan. "
    "Duoc phep tu sang tac tho ve vu tru, thien van hoac vat ly khi nguoi dung yeu cau, "
    "khong bi gioi han 3 den 4 cau, khong chep tho co san cua tac gia khac. "
    )
MAX_TURNS = 3 # so luot gan nhat gui cho claude
BASE_DIR = Path(__file__).parent
MEDIA_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}

def get_text(msg) -> str:
    """Join all text block and skip thinking block."""
    return "".join(block.text for block in msg.content if block.type == "text")


def calc_cost(usage)-> float:
    """Calculate the price of input and output when call."""
    cost_in = usage.input_tokens / 1_000_000 * PRICE_IN
    cost_out = usage.output_tokens / 1_000_000 * PRICE_OUT
    return cost_in + cost_out


def log_usage(msg):
    global total_cost
    cost = calc_cost(msg.usage)
    total_cost = total_cost + cost
    print(f"[usage] input={msg.usage.input_tokens} output={msg.usage.output_tokens} total=${total_cost:.6f}")


def stream_chat(history: list) -> str:
    start = time.perf_counter()
    ttft = None
    with client.messages.stream(
        model=MODEL,
        max_tokens=2000,
        messages=history,
        system=SYSTEM_PROMPT,
    ) as stream :
        for piece in stream.text_stream:
            if ttft is None:
                ttft = time.perf_counter() - start
            print(piece,end="",flush=True)
        final= stream.get_final_message()
    total = time.perf_counter() - start
    print()
    log_usage(final)
    ttft_str = f"{ttft:.2f}s" if ttft is not None else "n/a"
    print(f"[time] TTFT={ttft_str} total={total:.2f}s")
    return get_text(final)

def trim_history(history: list, max_turn: int) -> list:
    """Giu max_turn luot gan nhat va cau hoi moi nhat."""
    keep = max_turn * 2 + 1
    trimmed = history[-keep:]
    while trimmed and trimmed[0]["role"] != "user":
        trimmed = trimmed[1:]
    return trimmed

def load_image(path: str) -> dict:
    """Read file image, return block image for API"""
    # bo dau nhay khi keo tha file vao terminal
    full_path = BASE_DIR / path.strip("\"'")

    media_type = MEDIA_TYPES.get(full_path.suffix.lower())
    if media_type is None:
        raise ValueError("chi ho tro png, jpg, jpeg, gif, webp")

    with open(full_path, "rb") as f:
        raw = f.read()
    data = base64.standard_b64encode(raw).decode("utf-8")

    return {
        "type": "image",
        "source":{
            "type": "base64",
            "media_type": media_type,
            "data": data,
        },
    }


if __name__ == "__main__":
    history = []
    
    try: 
        while True:
            user_input = input("\nBan: ").strip()

            if user_input.lower() in ("exit", "stop"):
                print(f"Final cost: ${total_cost:.6f}")
                break
            if user_input == "cost":
                print(f"Final price now: ${total_cost:.6f}")
                continue
            if user_input == "reset":
                history.clear()
                print("Deleted history.")
                continue
            if user_input == "paste":
                print("Paste the content.Type /end the single line to send.")
                lines = []
                
            
                while True:
                    line = input()
                    if line.strip() == "/end":
                        break
                    lines.append(line)
                user_input = "\n".join(lines)
            if user_input.startswith("image "):
                path = user_input[len("image "):].strip()
                question = input("The question of image: ").strip() or "Describe the image."

                try:
                    image_block = load_image(path)
                except FileNotFoundError:
                    print(f"[Loi] not found image: {path}")
                    continue
                except (OSError, ValueError) as e:
                    print(f"[Loi] cannot read image: {e}")
                    continue
                user_input = [
                    image_block,
                    {"type": "text", "text": question},
                ]
                

            if user_input == "":
                continue
            if total_cost >= MAX_COST:
                print(f"The limit of price ${MAX_COST:.6f}")
                break
            history.append({"role": "user", "content": user_input})
            to_send = trim_history(history, MAX_TURNS)
            print(f"[context] gui {len(to_send)}/{len(history)} tin")
            print("VON: ", end="")

            try:
                reply = stream_chat(to_send)
            except anthropic.APIError as e:
                history.pop()
                print(f"\n[Loi API] {type(e).__name__}: {e}")
                continue
            except Exception as e:
                history.pop()
                print(f"\n[Loi] {type(e).__name__}: {e}")
                continue
            history.append({"role": "assistant", "content": reply})        
    except (KeyboardInterrupt, EOFError):
        print(f"\nThoat. Final cost: ${total_cost:.6f}")