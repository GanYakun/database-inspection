from flask import Flask, jsonify, render_template, request
import requests
import json
import sys
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from sympy.physics.vector.printing import params
app = Flask(__name__)

CORP_ID = "wp4nJkEAAADz_pJWm1ASMpvJDlosVsyA"
SECRET = "874e5e5c70384f458793505bd8973c01"
ACCOUNT = "wo4nJkEAAAPmidyBgx479BBj3kYTI6Ww"
FORM_LIST_URL = (
    "https://qy.do1.com.cn/qiqiao2/console/api/v1/bpms-workbench/forms_manager/"
    "forms_published/?applicationId=&page=&pageSize=&formName=&_t={}"
)
FORM_DETAIL_URL = (
    "https://qiqiao.do1.com.cn/plus/cgi-bin/open/applications/{}/forms/{}"
)

def resource_path(relative_path):
    """获取运行时资源路径（兼容 pyinstaller 打包）"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

# ========== 1. 获取 access_key ==========
def get_access_key():
    url = "https://qiqiao.do1.com.cn/plus/cgi-bin/securities/access_key"

    params = {
        "timestamp": "1763085721",
        "random": "1",
        "corpId": CORP_ID,
        "secret": SECRET,
        "account": ACCOUNT
    }

    resp = requests.get(url, params=params)
    data = resp.json()

    return data["data"]

def get_token():
    access_key = get_access_key()
    url = "https://qiqiao.do1.com.cn/plus/cgi-bin/securities/qiqiao_token"

    params = {
        "timestamp": "1763085721",
        "random": "1",
        "corpId": CORP_ID,
        "secret": SECRET,
        "account": ACCOUNT,
        "accessKey": access_key
    }

    resp = requests.get(url, params=params)
    data = resp.json()

    return data["data"]

# ========== 2. 查询所有应用 ==========
def get_all_apps(token):
    url = "https://qy.do1.com.cn/qiqiao2/console/api/v1/bpms-workbench/applications"

    headers = {
        "x-auth0-token": "89a7f7e429151241d0f79fb6b1498f44"
    }
    print(token)
    params = {
        "delete": "false",
        "name": "",
        "applicationGroupId": "",
        "page": "",
        "pageSize": "",
        "display": "true",
        "isList": "false",
        "appStatus": "",
        "_t": "1763085721"
    }

    resp = requests.get(url, headers=headers, params=params)
    return resp.json()["data"]["list"]

# ========== 3. 检查敏感信息 ==========
def scan_sensitive(app_list):
    keywords = load_sensitive_words()

    results = []
    hit_apps = set()
    hit_count = 0

    for app in app_list:
        app_name = app.get("name", "")
        app_info = json.dumps(app, ensure_ascii=False)  # 将对象转为字符串以便搜索敏感词

        hits = [kw for kw in keywords if kw in app_info]

        if hits:
            results.append({
                "name": app_name,
                "sensitive": hits
            })
            hit_apps.add(app_name)
            hit_count += len(hits)

    summary = {
        "totalApps": len(app_list),
        "hitApps": len(hit_apps),
        "hitFields": hit_count
    }

    return summary, results

CONFIG_FILE = "sensitive_words.json"
# 获取敏感词
def load_sensitive_words():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return ["手机号", "身份证号"]

# ====== 模拟接口 ======
@app.route("/api/get_apps")
def get_apps():
    return jsonify([
        {"appId": 1, "appName": "人事管理系统"},
        {"appId": 2, "appName": "财务报销系统"}
    ])

@app.route("/api/get_forms")
def get_forms():
    return jsonify([
        {"formId": 1, "formName": "员工信息表", "fields": ["姓名", "手机号", "部门"]},
        {"formId": 2, "formName": "报销申请表", "fields": ["金额", "身份证号", "审批人"]}
    ])

@app.route("/api/get_pages")
def get_pages():
    return jsonify([
        {"pageId": 1, "pageName": "员工详情页", "content": "展示姓名、手机号等信息"},
        {"pageId": 2, "pageName": "报销页面", "content": "包含身份证号字段"}
    ])

# ====== 敏感字段配置 ======
@app.route("/api/sensitive", methods=["GET", "POST"])
def sensitive_config():
    if request.method == "POST":
        data = request.json.get("keywords", [])
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return jsonify({"msg": "保存成功"})
    else:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            data = ["身份证号", "手机号"]
        return jsonify(data)

# ========== 4. 对外接口：前端用这个 ==========
@app.route("/api/check_apps")
def check_apps():
    try:
        token = get_token()
        apps = get_all_apps(token)
        summary, results = scan_sensitive(apps)

        return jsonify({
            "summary": summary,
            "results": results
        })
    except Exception as e:
        return jsonify({"error": str(e)})

@app.route("/scan_forms", methods=["POST"])
def scan_forms():
    try:
        sensitive_words = load_sensitive_words()
        token = get_token()
        headers = {"x-auth0-token": "89a7f7e429151241d0f79fb6b1498f44"}
        form_list_url = FORM_LIST_URL.format(int(time.time()))
        resp = requests.get(form_list_url, headers=headers, timeout=15)
        data = resp.json()

        forms = data.get("data", {}).get("list", [])

        result = []  # 最终命中敏感字段的表单

        # 使用线程池异步请求表单详情
        def fetch_form_details(item):
            applicationId = item.get("applicationId")
            formModelId = item.get("id")
            formName = item.get("name")

            if not applicationId or not formModelId:
                return None

            # 请求表单详情
            detail_url = FORM_DETAIL_URL.format(applicationId, formModelId)
            resp2 = requests.get(detail_url, headers=headers, timeout=15)
            form_detail = resp2.json()

            form_str = str(form_detail)  # 转成字符串方便搜索

            # 搜索敏感字段
            hits = [w for w in sensitive_words if w in form_str]

            if hits:
                return {
                    "formName": formName,
                    "applicationId": applicationId,
                    "formModelId": formModelId,
                    "hits": hits
                }
            return None

        # 使用线程池并发处理请求
        with ThreadPoolExecutor(max_workers=50) as executor:
            # 提交所有任务
            future_to_form = {executor.submit(fetch_form_details, item): item for item in forms}
            
            # 收集结果
            for future in as_completed(future_to_form):
                form_result = future.result()
                if form_result:
                    result.append(form_result)

        return jsonify({
            "success": True,
            "totalForms": len(forms),
            "hitCount": len(result),
            "result": result
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

def resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)
@app.route("/")
def index():
    path = resource_path("templates/index.html")
    with open(path, "r", encoding="utf8") as f:
        return f.read()

if __name__ == "__main__":
    app.run(port=5000,debug=True)
