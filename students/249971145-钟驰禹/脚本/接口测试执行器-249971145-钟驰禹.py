# -*- coding: utf-8 -*-
"""
造口患者术后回访应用系统 · 接口测试用例执行器（正式版）

对应用例集：脚本/接口测试用例集-钟驰禹-20261231.md（TC-API-001 ~ TC-API-016）
执行方式：
    python 接口测试执行器-249971145-钟驰禹.py                 # 全部 16 条（性能用例各压 5 分钟）
    python 接口测试执行器-249971145-钟驰禹.py --skip-perf      # 仅 14 条功能用例
    python 接口测试执行器-249971145-钟驰禹.py --duration 60    # 性能用例压测时长改为 60 秒
    python 接口测试执行器-249971145-钟驰禹.py --only 004,013   # 只执行指定编号
    python 接口测试执行器-249971145-钟驰禹.py --base http://127.0.0.1:8091   # 经网关调用

前置条件：
    MySQL（3308）、Redis（6381）、后端 ostomy.jar（8080）已启动；
    存在可登录用户 15088889999 / 123456。

输出：
    控制台执行汇总 + 执行结果-YYYYmmdd-HHMMSS.json（字段与 .testcases.json 对齐）
"""
import json
import ssl
import sys
import time
import threading
import argparse
from datetime import datetime

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DEFAULT_BASE = "http://127.0.0.1:8080"
ACCOUNT = {"loginType": "010002", "phoneNumber": "15088889999", "password": "123456"}
EXECUTOR = "钟驰禹"
STUDENT_ID = "249971145"

# 性能阈值（与用例集 3 条 R-03 约定一致）
PERF = {
    "TC-API-015": {"path": "/baseUserInfo/login", "method": "POST", "payload": ACCOUNT,
                   "p95": 1000, "tps": 20, "conc": 20},
    "TC-API-016": {"path": "/dataDictionary/getAllDictionary", "method": "GET", "payload": None,
                   "p95": 500, "tps": 50, "conc": 20},
}


class Runner:
    def __init__(self, base):
        self.base = base.rstrip("/")
        self.session = requests.Session()
        self.token = None
        self.results = []

    # ---------- 基础请求 ----------
    def call(self, method, path, headers=None, params=None, json_body=None):
        url = self.base + path
        started = time.time()
        try:
            resp = self.session.request(method, url, headers=headers or {},
                                        params=params, json=json_body, timeout=20)
        except Exception as exc:
            return None, None, int((time.time() - started) * 1000), "%s: %s" % (type(exc).__name__, exc)
        cost = int((time.time() - started) * 1000)
        try:
            body = resp.json()
        except ValueError:
            body = None
        return resp, body, cost, None

    def auth_headers(self, token=None):
        return {"Authorization": token if token is not None else self.token}

    def record(self, case_id, title, ok, actual, status_code, cost, extra=None):
        item = {
            "id": case_id,
            "title": title,
            "status": "通过" if ok else "未通过",
            "actual": actual,
            "statusCode": status_code,
            "elapsedMs": cost,
            "executor": EXECUTOR,
            "studentId": STUDENT_ID,
            "executedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        if extra:
            item.update(extra)
        self.results.append(item)
        flag = "PASS" if ok else "FAIL"
        print("[%s] %s %s | HTTP %s | %sms | %s" % (flag, case_id, title, status_code, cost, actual))
        return item

    # ---------- 登录凭据 ----------
    def login_for_token(self):
        resp, body, cost, err = self.call("POST", "/baseUserInfo/login",
                                          headers={"Content-Type": "application/json"},
                                          json_body=ACCOUNT)
        if err or not body or not body.get("data"):
            raise RuntimeError("登录获取 token 失败，请检查后端与数据库/Redis：%s" % (err or body))
        self.token = body["data"]["token"]

    # ---------- 功能用例 ----------
    def tc_001(self):
        resp, body, cost, err = self.call("POST", "/baseUserInfo/login",
                                          headers={"Content-Type": "application/json"}, json_body=ACCOUNT)
        if err:
            return self.record("TC-API-001", "手机号登录-正常调用", False, err, "N/A", cost)
        data = body.get("data") or {}
        ok = (resp.status_code == 200 and body.get("success") is True and body.get("code") == "SUCCESS"
              and data.get("token") and data.get("userId") == 1 and data.get("role") == "005888")
        actual = "HTTP %s，success=%s，code=%s，token=%s，userId=%s，role=%s" % (
            resp.status_code, body.get("success"), body.get("code"),
            "已签发" if data.get("token") else "空", data.get("userId"), data.get("role"))
        self.token = data.get("token") or self.token
        return self.record("TC-API-001", "手机号登录-正常调用", ok, actual, resp.status_code, cost)

    def tc_002(self):
        payload = dict(ACCOUNT, password="wrong_pwd")
        resp, body, cost, err = self.call("POST", "/baseUserInfo/login",
                                          headers={"Content-Type": "application/json"}, json_body=payload)
        if err:
            return self.record("TC-API-002", "手机号登录-密码错误", False, err, "N/A", cost)
        data = body.get("data")
        ok = (body.get("success") is False and body.get("code") == "BUSINESS_ERROR"
              and "密码错误" in (body.get("message") or "") and not (isinstance(data, dict) and data.get("token")))
        actual = "HTTP %s，success=%s，code=%s，message=%s" % (
            resp.status_code, body.get("success"), body.get("code"), body.get("message"))
        return self.record("TC-API-002", "手机号登录-密码错误", ok, actual, resp.status_code, cost)

    def tc_003(self):
        payload = dict(ACCOUNT, phoneNumber="")
        resp, body, cost, err = self.call("POST", "/baseUserInfo/login",
                                          headers={"Content-Type": "application/json"}, json_body=payload)
        if err:
            return self.record("TC-API-003", "手机号登录-手机号为空", False, err, "N/A", cost)
        data = body.get("data")
        ok = (body.get("success") is False and body.get("code") == "BUSINESS_ERROR"
              and "用户未注册" in (body.get("message") or ""))
        actual = "HTTP %s，success=%s，code=%s，message=%s" % (
            resp.status_code, body.get("success"), body.get("code"), body.get("message"))
        return self.record("TC-API-003", "手机号登录-手机号为空", ok, actual, resp.status_code, cost)

    def tc_004(self):
        payload = dict(ACCOUNT, loginType="999999")
        resp, body, cost, err = self.call("POST", "/baseUserInfo/login",
                                          headers={"Content-Type": "application/json"}, json_body=payload)
        if err:
            return self.record("TC-API-004", "手机号登录-登录类型非法", False, err, "N/A", cost)
        msg = body.get("message") or ""
        # 预期：返回明确业务错误码且提示登录类型不合法，不得落到兜底的「未知异常」
        ok = (body.get("success") is False and body.get("code") not in (None, "", "UNKNOWN_ERROR")
              and "未知异常" not in msg)
        actual = "HTTP %s，success=%s，code=%s，message=%s" % (
            resp.status_code, body.get("success"), body.get("code"), msg)
        return self.record("TC-API-004", "手机号登录-登录类型非法", ok, actual, resp.status_code, cost)

    def tc_005(self):
        resp, body, cost, err = self.call("GET", "/baseUserInfo/getMyInfo", headers=self.auth_headers())
        if err:
            return self.record("TC-API-005", "用户信息查询-携带有效 token", False, err, "N/A", cost)
        data = body.get("data") or {}
        ok = (body.get("success") is True and body.get("code") == "SUCCESS"
              and data.get("name") == "admin" and data.get("userId") == 1)
        actual = "HTTP %s，success=%s，code=%s，name=%s，userId=%s" % (
            resp.status_code, body.get("success"), body.get("code"), data.get("name"), data.get("userId"))
        return self.record("TC-API-005", "用户信息查询-携带有效 token", ok, actual, resp.status_code, cost)

    def tc_006(self):
        resp, body, cost, err = self.call("GET", "/baseUserInfo/getMyInfo", headers={})
        if err:
            return self.record("TC-API-006", "用户信息查询-未携带 token", False, err, "N/A", cost)
        ok = body.get("success") is False and body.get("code") == "LOGIN_ERROR" and "token为空" in (body.get("message") or "")
        actual = "HTTP %s，success=%s，code=%s，message=%s" % (
            resp.status_code, body.get("success"), body.get("code"), body.get("message"))
        return self.record("TC-API-006", "用户信息查询-未携带 token", ok, actual, resp.status_code, cost)

    def tc_007(self):
        resp, body, cost, err = self.call("GET", "/baseUserInfo/getMyInfo",
                                          headers={"Authorization": "invalid_token_xxx"})
        if err:
            return self.record("TC-API-007", "用户信息查询-无效 token", False, err, "N/A", cost)
        ok = body.get("success") is False and body.get("code") == "LOGIN_ERROR" and "token失效" in (body.get("message") or "")
        actual = "HTTP %s，success=%s，code=%s，message=%s" % (
            resp.status_code, body.get("success"), body.get("code"), body.get("message"))
        return self.record("TC-API-007", "用户信息查询-无效 token", ok, actual, resp.status_code, cost)

    def tc_008(self):
        resp, body, cost, err = self.call("GET", "/dataDictionary/getAllDictionary", headers=self.auth_headers())
        if err:
            return self.record("TC-API-008", "数据字典查询-携带有效 token", False, err, "N/A", cost)
        data = body.get("data")
        groups = len(data) if isinstance(data, dict) else (len(data) if isinstance(data, list) else 0)
        ok = body.get("success") is True and body.get("code") == "SUCCESS" and groups >= 12
        actual = "HTTP %s，success=%s，code=%s，字典分组=%s 类" % (
            resp.status_code, body.get("success"), body.get("code"), groups)
        return self.record("TC-API-008", "数据字典查询-携带有效 token", ok, actual, resp.status_code, cost)

    def tc_009(self):
        resp, body, cost, err = self.call("GET", "/dataDictionary/getAllDictionary", headers={})
        if err:
            return self.record("TC-API-009", "数据字典查询-未携带 token", False, err, "N/A", cost)
        ok = body.get("success") is False and body.get("code") == "LOGIN_ERROR"
        actual = "HTTP %s，success=%s，code=%s，message=%s" % (
            resp.status_code, body.get("success"), body.get("code"), body.get("message"))
        return self.record("TC-API-009", "数据字典查询-未携带 token", ok, actual, resp.status_code, cost)

    def _patient_detail(self, case_id, title, value, expect_success, expect_code, extra_ok=None):
        resp, body, cost, err = self.call("GET", "/basePatientInfo/detail/%s" % value, headers=self.auth_headers())
        if err:
            return self.record(case_id, title, False, err, "N/A", cost)
        if body is None:
            actual = "HTTP %s，返回 Spring 默认错误页（Whitelabel Error Page），无业务码" % resp.status_code
            return self.record(case_id, title, False, actual, resp.status_code, cost)
        ok = resp.status_code == 200 and body.get("success") is expect_success and body.get("code") == expect_code
        if ok and extra_ok:
            ok = extra_ok(body)
        actual = "HTTP %s，success=%s，code=%s，message=%s" % (
            resp.status_code, body.get("success"), body.get("code"), body.get("message"))
        return self.record(case_id, title, ok, actual, resp.status_code, cost)

    def tc_010(self):
        return self._patient_detail("TC-API-010", "患者详情查询-记录存在", 42, True, "SUCCESS",
                                    extra_ok=lambda b: isinstance(b.get("data"), dict) and b["data"])

    def tc_011(self):
        return self._patient_detail("TC-API-011", "患者详情查询-记录不存在", 999999, False, "BUSINESS_ERROR")

    def tc_012(self):
        resp, body, cost, err = self.call("GET", "/basePatientInfo/detail/abc", headers=self.auth_headers())
        if err:
            return self.record("TC-API-012", "患者详情查询-路径参数非法", False, err, "N/A", cost)
        ok = (resp.status_code == 400 and body is not None and body.get("code") == "PARAM_TYPE_ERROR")
        if body is None:
            actual = "HTTP %s，返回 Spring 默认错误页，未返回参数类型错误业务码" % resp.status_code
            return self.record("TC-API-012", "患者详情查询-路径参数非法", False, actual, resp.status_code, cost)
        actual = "HTTP %s，code=%s，message=%s" % (resp.status_code, body.get("code"), body.get("message"))
        return self.record("TC-API-012", "患者详情查询-路径参数非法", ok, actual, resp.status_code, cost)

    def tc_013(self):
        payload = {"currentPage": 1, "pageSize": 5}
        resp, body, cost, err = self.call("POST", "/baseAdmin/queryUserList",
                                          headers=self.auth_headers(), json_body=payload)
        if err:
            return self.record("TC-API-013", "用户列表分页查询-正常分页", False, err, "N/A", cost)
        data = body.get("data") or {}
        rows = data.get("list") if isinstance(data.get("list"), list) else []
        ok = (body.get("success") is True and data.get("totalCount") == 6
              and data.get("pageSize") == 5 and len(rows) == 5)
        actual = "HTTP %s，success=%s，totalCount=%s，pageSize=%s，list=%s 条" % (
            resp.status_code, body.get("success"), data.get("totalCount"), data.get("pageSize"), len(rows))
        return self.record("TC-API-013", "用户列表分页查询-正常分页", ok, actual, resp.status_code, cost)

    def tc_014(self):
        resp, body, cost, err = self.call("POST", "/baseAdmin/queryUserList",
                                          headers=self.auth_headers(), json_body={})
        if err:
            return self.record("TC-API-014", "用户列表分页查询-必填参数缺失", False, err, "N/A", cost)
        code = (body or {}).get("code")
        ok = resp.status_code == 400 and code == "PARAM_FORMAT_ERROR"
        actual = "HTTP %s，success=%s，code=%s，message=%s" % (
            resp.status_code, (body or {}).get("success"), code, (body or {}).get("message"))
        return self.record("TC-API-014", "用户列表分页查询-必填参数缺失", ok, actual, resp.status_code, cost)

    # ---------- 性能用例 ----------
    def run_perf(self, case_id, title, duration):
        cfg = PERF[case_id]
        path, method, payload, conc = cfg["path"], cfg["method"], cfg["payload"], cfg["conc"]
        headers = {"Content-Type": "application/json"}
        if case_id == "TC-API-016":
            headers = self.auth_headers()

        latencies, errors = [], {}
        lock = threading.Lock()
        stop_at = time.time() + duration

        def worker():
            # 每个线程独立长连接，避免短连接耗尽本地端口造成假失败
            sess = requests.Session()
            local_lat, local_err = [], {}
            while time.time() < stop_at:
                t0 = time.time()
                try:
                    resp = sess.request(method, self.base + path, json=payload,
                                        headers=headers, timeout=20)
                    cost = (time.time() - t0) * 1000
                    local_lat.append(cost)
                    if resp.status_code != 200:
                        key = "HTTP_%s" % resp.status_code
                        local_err[key] = local_err.get(key, 0) + 1
                    else:
                        try:
                            body = resp.json()
                        except ValueError:
                            local_err["NON_JSON"] = local_err.get("NON_JSON", 0) + 1
                            continue
                        if body.get("success") is not True:
                            key = str(body.get("code"))
                            local_err[key] = local_err.get(key, 0) + 1
                except Exception as exc:
                    local_err[type(exc).__name__] = local_err.get(type(exc).__name__, 0) + 1
            with lock:
                latencies.extend(local_lat)
                for k, v in local_err.items():
                    errors[k] = errors.get(k, 0) + v

        threads = [threading.Thread(target=worker) for _ in range(conc)]
        started = time.time()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        elapsed = time.time() - started

        total = len(latencies)
        failed = sum(errors.values())
        latencies.sort()

        def pct(p):
            if not latencies:
                return 0.0
            idx = min(len(latencies) - 1, int(round(p / 100.0 * (len(latencies) - 1))))
            return round(latencies[idx], 1)

        tps = round(total / elapsed, 1) if elapsed else 0
        avg = round(sum(latencies) / total, 1) if total else 0
        err_rate = round(failed / total * 100, 2) if total else 100.0
        p95 = pct(95)
        ok = (p95 <= cfg["p95"] and tps >= cfg["tps"] and err_rate == 0 and total > 0)
        actual = ("%d 并发 %d 秒，请求 %d 次，TPS %s，平均 %sms，P95 %sms，P99 %sms，错误率 %s%%%s"
                  % (conc, duration, total, tps, avg, p95, pct(99), err_rate,
                     ("，错误明细 " + json.dumps(errors, ensure_ascii=False)) if errors else ""))
        return self.record(case_id, title, ok, actual, 200 if total else "N/A", int(elapsed * 1000),
                           extra={"perf": {"concurrency": conc, "durationSec": duration, "total": total,
                                           "tps": tps, "avgMs": avg, "p95Ms": p95, "p99Ms": pct(99),
                                           "errorRate": err_rate, "errors": errors}})

    def tc_015(self, duration):
        return self.run_perf("TC-API-015", "手机号登录-基准性能", duration)

    def tc_016(self, duration):
        return self.run_perf("TC-API-016", "数据字典查询-基准性能", duration)


def main():
    parser = argparse.ArgumentParser(description="接口测试用例执行器（TC-API-001 ~ TC-API-016）")
    parser.add_argument("--base", default=DEFAULT_BASE, help="被测服务地址，默认 %s" % DEFAULT_BASE)
    parser.add_argument("--duration", type=int, default=300, help="性能用例压测时长（秒），默认 300")
    parser.add_argument("--skip-perf", action="store_true", help="跳过 015/016 两条性能用例")
    parser.add_argument("--only", default="", help="只执行指定编号，逗号分隔，如 004,013")
    parser.add_argument("--output", default="", help="结果 JSON 输出路径，默认自动生成")
    args = parser.parse_args()

    runner = Runner(args.base)
    print("被测服务：%s" % runner.base)
    try:
        runner.login_for_token()
        print("登录成功，token 已获取\n")
    except Exception as exc:
        print("初始化失败：%s" % exc)
        return 2

    plan = [
        ("TC-API-001", runner.tc_001), ("TC-API-002", runner.tc_002),
        ("TC-API-003", runner.tc_003), ("TC-API-004", runner.tc_004),
        ("TC-API-005", runner.tc_005), ("TC-API-006", runner.tc_006),
        ("TC-API-007", runner.tc_007), ("TC-API-008", runner.tc_008),
        ("TC-API-009", runner.tc_009), ("TC-API-010", runner.tc_010),
        ("TC-API-011", runner.tc_011), ("TC-API-012", runner.tc_012),
        ("TC-API-013", runner.tc_013), ("TC-API-014", runner.tc_014),
    ]
    only = [x.strip().upper() for x in args.only.split(",") if x.strip()]
    # 允许简写：015 / TC-API-015 均可
    only = [x if x.startswith("TC-API-") else "TC-API-" + x.zfill(3) for x in only]
    for case_id, func in plan:
        if only and case_id not in only:
            continue
        func()
    if not args.skip_perf:
        for case_id, func in (("TC-API-015", runner.tc_015), ("TC-API-016", runner.tc_016)):
            if only and case_id not in only:
                continue
            print("  性能用例 %s 开始，20 并发 / %s 秒 ..." % (case_id, args.duration))
            func(args.duration)

    passed = sum(1 for r in runner.results if r["status"] == "通过")
    failed = len(runner.results) - passed
    print("\n执行汇总：共 %d 条，通过 %d 条，未通过 %d 条" % (len(runner.results), passed, failed))
    for r in runner.results:
        if r["status"] == "未通过":
            print("  未通过 %s %s → %s" % (r["id"], r["title"], r["actual"][:80]))

    out = args.output or ("执行结果-%s.json" % datetime.now().strftime("%Y%m%d-%H%M%S"))
    payload = {
        "executor": EXECUTOR,
        "studentId": STUDENT_ID,
        "baseUrl": runner.base,
        "runAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {"total": len(runner.results), "passed": passed, "failed": failed},
        "cases": runner.results,
    }
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print("结果已写入：%s" % out)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
