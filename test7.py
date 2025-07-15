from __future__ import annotations
import serial.tools.list_ports
import os, math, time, csv, serial, tkinter as tk
from tkinter import filedialog, messagebox
import serial.tools.list_ports
from pspython import pspyinstruments, pspymethods, pspyfiles
import asyncio


def detect_device_name(port_info):
    manu = (port_info.manufacturer or "").lower()
    if "wch" in manu:
        return "Arduino Nano"
    elif "ftdi" in manu:
        return "PalmSens EmStat Pico"
    else:
        return port_info.description or "Unknown Device"

def gui_get_user_inputs():
    root = tk.Tk()
    root.title("Select COM port and Method/Session Files")
    root.geometry("500x550")

    selected_com = tk.StringVar()
    selected_method = tk.StringVar()

    repeat_times = tk.StringVar()
    delay_between_rounds = tk.StringVar()
    delay_between_measurements = tk.StringVar()

    tk.Label(root, text="Select COM Port:").pack()
    ports_info = list(serial.tools.list_ports.comports())
    if not ports_info:
        messagebox.showerror("Error", "No COM Port Available")
        root.destroy()
        exit()

    port_display_list = [
        f"{p.device} - {detect_device_name(p)}" for p in ports_info
    ]
    port_dict = {display: p.device for display, p in zip(port_display_list, ports_info)}
    com_menu = tk.OptionMenu(root, selected_com, *port_display_list)
    com_menu.pack()

    default_display = None             # ① 默认值占位
    for disp, p in zip(port_display_list, ports_info):
        if detect_device_name(p) == "Arduino Nano":
            default_display = disp     # ② 找到 Arduino Nano 就用它
            break
    if default_display is None:        # ③ 没找到就用最后一个
        default_display = port_display_list[-1]
    selected_com.set(default_display)  # ④ 设置默认项

    def select_method():
        path = filedialog.askopenfilename(filetypes=[("Method files", "*.psmethod")])
        if path:
            selected_method.set(path)

    tk.Button(root, text="Select .psmethod File", command=select_method).pack()
    tk.Label(root, textvariable=selected_method, wraplength=450).pack()

    tk.Label(root, text="Total # of Scans (positive integer):").pack()
    tk.Entry(root, textvariable=repeat_times).pack()

    tk.Label(root, text="Delay Between Each Round (seconds):").pack()
    tk.Entry(root, textvariable=delay_between_rounds).pack()

    tk.Label(root, text="Delay Between Consecutive Measurements (seconds):").pack()
    tk.Entry(root, textvariable=delay_between_measurements).pack()

    def confirm():
        if not selected_method.get():
            messagebox.showwarning(
                "Reminder",
                "Please select a .psmethod file."
            )
            return
        try:
            rpt = int(repeat_times.get())
            d1  = int(delay_between_rounds.get())
            d2  = int(delay_between_measurements.get())
            if rpt <= 0 or d1 < 0 or d2 < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid Input",
                "All values must be positive integers"
            )
            return
        root.quit()

    tk.Button(root, text="Start",
              command=confirm).pack(pady=15)
    root.mainloop()
    root.destroy()

    # ↓ 返回值不再包含输出目录
    return (
        port_dict[selected_com.get()],   # COM_PORT
        selected_method.get(),           # MethodPath
        int(repeat_times.get()),
        int(delay_between_rounds.get()),
        int(delay_between_measurements.get())
    )

# ---------- CSV 目录 + Writer 工具 ----------
def ensure_dir(path: str):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)
    return path

def open_writer(path: str, header: list[str]):
    """若文件为空则写表头；返回 (file_handle, csv_writer)。"""
    f = open(path, "a", newline="")
    if f.tell() == 0:
        csv.writer(f).writerow(header)
    return f, csv.writer(f)

# ---------- 硬件初始化 ----------
async def setup_instruments(cb_factory):
    instruments = await pspyinstruments.discover_instruments_async()
    print(f"🔍 Found {len(instruments)} instrument(s).")
    managers = {}
    # index 从 1 开始，确保 channel 1 = 主通道
    for idx, inst in enumerate(instruments, start=1):
        m = pspyinstruments.InstrumentManagerAsync(
            new_data_callback=cb_factory(idx)
        )
        ok = await m.connect(inst)
        if not ok:
            raise RuntimeError(f"❌ Cannot connect to instrument {idx}")
        managers[idx] = m
        print(f"✅ Connected instrument {idx}: {inst.name}")
    return managers

async def run_one_synchronized_measurement(managers: dict, method):
    main_id = 1
    followers = [m for cid, m in managers.items() if cid != main_id]

    init_tasks, meas_tasks = [], []
    for m in followers:
        init_t, res_t = m.initiate_hardware_sync_follower_channel(method)
        init_tasks.append(init_t)
        meas_tasks.append(res_t)

    await asyncio.gather(*init_tasks)               # followers ready
    meas_tasks.append(managers[main_id].measure(method))
    return await asyncio.gather(*meas_tasks)        # 不再使用返回值，但保留

async def full_protocol(
        COM_PORT, base_dir, method_file,
        repeat_times, delay_rounds, delay_each):

    buffer: dict[int, dict[int, dict[int, list[tuple]]]] = {}
    ser = serial.Serial(COM_PORT, 9600, timeout=1)
    time.sleep(2)

    base_dir = ensure_dir(base_dir)
    method = pspyfiles.load_method_file(method_file)
    method.use_hardware_sync = True

    file_cache: dict[tuple[int, int], tuple[object, csv.writer]] = {}
    current_round, current_cmd = 0, 0

    def writer_for(channel: int):
        """按 (round, channel) 拿/建 writer，带缓存在 file_cache。"""
        key = (current_round, channel)
        if key not in file_cache:
            fname = os.path.join(base_dir, f"round{current_round}_chan{channel}.csv")
            f, w = open_writer(
                fname,
                header=["command", "point_index", "x", "y"]
            )
            file_cache[key] = (f, w)
        return file_cache[key][1]

    def cb_factory(channel: int):
        def _cb(new_data):
            round_buf = buffer.setdefault(current_round, {}) \
                .setdefault(channel, {}) \
                .setdefault(current_cmd, [])
            for pt in new_data:
                round_buf.append((
                    pt.get("index"),
                    pt.get("x"),
                    pt.get("y"),
                ))

        return _cb

    managers = await setup_instruments(cb_factory)

    # ──────── 循环测量 ─────────
    for r in range(1, repeat_times + 1):
        current_round = r
        print(f"\n▶ Round {r}/{repeat_times}")

        for cmd in (1, 2, 3, 4):
            current_cmd = cmd
            print(f"📡 Send '{cmd}' to serial")
            ser.write(str(cmd).encode())
            time.sleep(delay_each)

            try:
                await run_one_synchronized_measurement(managers, method)
            except Exception as e:
                print(f"❌ Measurement error: {e}")


        for channel, cmd_dict in buffer.pop(current_round, {}).items():
            # rows: point_index -> dict(col:value)
            rows: dict[int, dict[str, float]] = {}
            for cmd_id, points in cmd_dict.items():
                for idx, x, y in points:
                    row = rows.setdefault(idx, {"point_index": idx})
                    row[f"cmd{cmd_id}_x"] = x
                    row[f"cmd{cmd_id}_y"] = y

            # 排序 & 列序
            ordered_cols = ["point_index"] + [
                f"cmd{c}_{xy}"
                for c in (1, 2, 3, 4)
                for xy in ("x", "y")
            ]
            rows_list = [rows[k] for k in sorted(rows)]
            # 确保缺失列补空串
            for row in rows_list:
                for col in ordered_cols:
                    row.setdefault(col, "")

            # 写文件
            fname = os.path.join(
                base_dir, f"round{current_round}_chan{channel}.csv"
            )
            with open(fname, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=ordered_cols)
                w.writeheader()
                w.writerows(rows_list)
            print(f"💾 saved {fname}")

        if r < repeat_times:
            print(f"⏳ Wait {delay_rounds}s before next round …")
            time.sleep(delay_rounds)

    # ---------- 清理 ----------
    for (f, _) in file_cache.values():
        f.close()
    ser.close()
    await asyncio.gather(*[m.disconnect() for m in managers.values()])
    print("🏁 All rounds done.")

# ---------- 主程序 ----------
if __name__ == "__main__":
    (COM_PORT, MethodPath,
     Repeat, DelayR, DelayE) = gui_get_user_inputs()

    out_dir = os.path.join(
        os.path.dirname(MethodPath),
        "round_files"  # 若你想直接用同级目录就删掉这一行
    )
    method = pspyfiles.load_method_file(MethodPath)
    method.use_hardware_sync = True
    est = math.ceil(pspymethods.get_method_estimated_duration(method))
    totaltimeins = ((3 * DelayE) + (4 * est) + (Repeat * DelayR))
    totaltimeinm = round(((3 * DelayE) + (4 * est) + (Repeat * DelayR)) / 60, 2)
    totaltimeinh = round(((3 * DelayE) + (4 * est) + (Repeat * DelayR)) / 3600, 3)

    print(f"COM: {COM_PORT}")
    print(f"Total ×{Repeat}, Delay round {DelayR}s, Delay scan {DelayE}s")
    print('Estimated duration for the whole protocol:', totaltimeins, 'seconds or', totaltimeinm, 'minutes or', totaltimeinh, 'hours')
    print(f"Output dir: {out_dir}")

    asyncio.run(full_protocol(
        COM_PORT,
        out_dir,
        MethodPath,
        Repeat,
        DelayR,
        DelayE
    ))