import re
import requests
import pandas as pd
from io import BytesIO
from datetime import datetime, timedelta
from supabase import create_client

SUPABASE_URL = "https://" + "aknmmlwandyvjexilzvs" + ".supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImFrbm1tbHdhbmR5dmpleGlsenZzIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTc3MDQzNTIsImV4cCI6MjExMzI4MDM1Mn0.NImrhZqDmZXZ7j6hLDCb8fPmvY9MGIEoj6RUMBphfU0"

def run_sync(sheet_url: str):
    domain_prefix = "docs." + "google" + ".com"
    if not sheet_url or domain_prefix not in sheet_url:
        return 0, "未配置有效的谷歌表格链接"
    m = re.search(r"/d/([a-zA-Z0-9-_]+)", sheet_url)
    if not m:
        return 0, "无法解析谷歌表格 ID"
    file_id = m.group(1)

    base_sheet_url = "https://" + domain_prefix + "/spreadsheets/d/" + file_id
    try:
        html_resp = requests.get(base_sheet_url + "/edit", timeout=30)
        html_txt = html_resp.text

        def find_gid_by_keywords(keywords):
            # 在谷歌表格网页源码中按工作表名称精准匹配永久 gid
            for kw in keywords:
                pat = re.compile(r'"name"\s*:\s*"([^"]*' + re.escape(kw) + r'[^"]*)"[^}]*?"id"\s*:\s*"?(\d+)"?')
                mt = pat.search(html_txt)
                if mt:
                    return mt.group(2)
                pat_rev = re.compile(r'"id"\s*:\s*"?(\d+)"?[^}]*?"name"\s*:\s*"([^"]*' + re.escape(kw) + r'[^"]*)"')
                mt2 = pat_rev.search(html_txt)
                if mt2:
                    return mt2.group(1)
            return None

        main_gid = find_gid_by_keywords(["CPA渠道", "CPA"]) or "0"
        det_gid = find_gid_by_keywords(["首充123单客损", "首充"])

        resp_main = requests.get(f"{base_sheet_url}/export?format=csv&gid={main_gid}", timeout=90)
        if resp_main.status_code != 200 or b"<html" in resp_main.content[:200].lower():
            return 0, "谷歌表格下载失败！请确认已开启【知道链接的任何人可查看】。"
        df_main = pd.read_csv(BytesIO(resp_main.content), header=None, low_memory=False)

        df_detail = pd.DataFrame()
        if det_gid:
            resp_det = requests.get(f"{base_sheet_url}/export?format=csv&gid={det_gid}", timeout=90)
            if resp_det.status_code == 200 and b"<html" not in resp_det.content[:200].lower():
                df_detail = pd.read_csv(BytesIO(resp_det.content), header=None, low_memory=False)
    except Exception as e:
        return 0, f"网络请求或解析异常：{e}"

    def c_int(row, i):
        if i >= len(row): return 0
        v = str(row[i]).strip().replace(',', '')
        try: return int(float(v)) if v and v not in ["nan", "None"] else 0
        except: return 0

    def c_flt(row, i):
        if i >= len(row): return 0.0
        v = str(row[i]).strip().replace(',', '')
        try: return float(v) if v and v not in ["nan", "None"] else 0.0
        except: return 0.0

    def c_str(row, i, d=""):
        if i >= len(row): return d
        val = str(row[i]).replace('\u3000', ' ').strip()
        return d if val in ["nan", "None", ""] else val

    suffix_to_real = {}
    main_rows = df_main.values.tolist()[1:]
    for row in main_rows:
        if len(row) < 11: continue
        ch_tmp = c_str(row, 9)
        op_tmp = c_str(row, 10)
        if ch_tmp and "鼎力" not in ch_tmp and "/" in op_tmp:
            sfx = op_tmp.split("/", 1)[1].strip()
            if sfx:
                suffix_to_real[sfx] = (ch_tmp, op_tmp)

    def normalize_ch_op(ch_raw, op_raw):
        if ("鼎力" in ch_raw or "鼎力" in op_raw) and "/" in op_raw:
            sfx = op_raw.split("/", 1)[1].strip()
            if sfx in suffix_to_real:
                return suffix_to_real[sfx]
        return ch_raw, op_raw

    big_first_map = {}
    big_third_map = {}
    hgr_map = {}
    if not df_detail.empty:
        for row in df_detail.values.tolist()[1:]:
            if len(row) < 19: continue
            try: d_date = pd.to_datetime(str(row[1]).strip()).strftime('%Y-%m-%d')
            except: continue
            d_card = c_str(row, 9)
            d_ch, d_op = normalize_ch_op(c_str(row, 10), c_str(row, 11))
            d_m = c_str(row, 12)
            age = c_int(row, 13)
            p1 = c_int(row, 15)
            p3 = c_int(row, 18)
            hgr_v = c_int(row, 26)
            k = (d_date, d_card, d_ch, d_op, d_m)
            if age > 23:
                big_first_map[k] = big_first_map.get(k, 0) + p1
                big_third_map[k] = big_third_map.get(k, 0) + p3
            if hgr_v > 0:
                hgr_map[k] = hgr_map.get(k, 0) + hgr_v

    bj_now = datetime.utcnow() + timedelta(hours=8)
    cutoff_str = (bj_now - timedelta(days=30)).strftime('%Y-%m-%d')

    records = []
    for row_idx, row in enumerate(main_rows):
        if len(row) < 13: continue
        raw_d = str(row[0]).strip()
        if "粉量" in raw_d or "当天日期" in raw_d or "合计" in raw_d or "总计" in raw_d:
            continue
        try: rec_date = pd.to_datetime(raw_d).strftime('%Y-%m-%d')
        except: continue
        if rec_date < cutoff_str:
            continue
        raw_ret = c_str(row, 1)
        code_id = c_str(row, 2)
        card_k = c_str(row, 8)
        ret_date = rec_date if ("当日" in raw_ret) else "2000-01-01"
        ch, op = normalize_ch_op(c_str(row, 9, "未知渠道"), c_str(row, 10, "未知打手"))
        mtd = c_str(row, 11, "未知姿势")
        dl = c_int(row, 12)
        p1 = c_int(row, 13)
        s1 = c_int(row, 14)
        s2 = c_int(row, 15)
        p3 = c_int(row, 16)
        p4 = c_int(row, 17)
        p5 = c_int(row, 18)
        p6 = c_int(row, 19)
        loss = c_flt(row, 20)
        rcost = c_flt(row, 22)

        if dl == 0 and p1 == 0 and p3 == 0 and loss == 0 and rcost == 0:
            continue
        k = (rec_date, card_k, ch, op, mtd)
        op_id = f"{file_id}_{rec_date}_{code_id}_{card_k}_{row_idx}"
        records.append({
            "op_id": op_id, "record_date": rec_date, "return_date": ret_date,
            "card_key": card_k, "channel": ch, "operator_name": op, "method": mtd,
            "downloads": dl, "first_pay": p1, "big_first_pay": big_first_map.get(k, 0),
            "second_pay": s1, "third_pay": p3, "big_third_pay": big_third_map.get(k, 0),
            "fourth_pay": p4, "fifth_pay": p5, "sixth_pay": p6,
            "customer_loss": loss, "resource_cost": rcost, "huiguorou": hgr_map.get(k, 0)
        })

    if not records:
        return 0, "在【CPA渠道表】中未解析到最近30天内的有效数据"

    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    supabase.table("channel_stats").delete().like("op_id", f"{file_id}_%").execute()
    supabase.table("channel_stats").delete().lt("record_date", cutoff_str).execute()

    for i in range(0, len(records), 500):
        supabase.table("channel_stats").upsert(records[i:i+500]).execute()
    return len(records), "已从【CPA渠道表】全量无截断同步完成"

if __name__ == "__main__":
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    cfg = sb.table("app_config").select("sheet_url").eq("id", 1).execute()
    if cfg.data and cfg.data[0].get("sheet_url"):
        c, m = run_sync(cfg.data[0]["sheet_url"])
        if c > 0:
            now_s = (datetime.utcnow() + timedelta(hours=8)).strftime('%Y-%m-%d %H:%M:%S')
            sb.table("app_config").upsert({"id": 1, "last_updated": now_s}).execute()
