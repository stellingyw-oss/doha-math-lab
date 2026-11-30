#!/usr/bin/env python3
"""
도하 수학 실험실 — 로컬 화면 검증
  iPhone 390x844 / iPad 1024x768 에서 3개 탭 모두
  · 가로 넘침 0px
  · JS 오류 0건
  · 핵심 인터랙션(칼 자르기 / 블록 붙이기 / 퀴즈 3문제) 동작
스크린샷: downloads/2026-11-30/doha_math_{gcd,lcm,quiz}.png
"""
import os
import sys
import json
import pathlib

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = (ROOT / "index.html").as_uri()
OUT = pathlib.Path("/workspace/downloads/2026-11-30")
OUT.mkdir(parents=True, exist_ok=True)

VIEWPORTS = [
    ("iphone", 390, 844, 3),
    ("ipad", 1024, 768, 2),
]

TABS = ["gcd", "lcm", "quiz"]

OVERFLOW_JS = """
() => {
  const de = document.documentElement;
  const out = {
    docOverflow: de.scrollWidth - de.clientWidth,
    bodyOverflow: document.body.scrollWidth - de.clientWidth,
    vw: window.innerWidth,
    culprits: []
  };
  const scrollable = (el) => {
    for (let p = el.parentElement; p; p = p.parentElement) {
      const st = getComputedStyle(p);
      if (/(auto|scroll)/.test(st.overflowX)) return true;
    }
    return false;
  };
  document.querySelectorAll('body *').forEach(el => {
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden') return;
    if (el.closest('.fx')) return; // 축하 파티클은 화면 밖으로 날아가는 장식
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return;
    if (r.right > window.innerWidth + 0.6 || r.left < -0.6) {
      if (!scrollable(el)) {
        out.culprits.push({
          tag: el.tagName.toLowerCase(),
          cls: el.className && el.className.toString().slice(0, 60),
          left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width)
        });
      }
    }
  });
  out.culprits = out.culprits.slice(0, 12);
  return out;
}
"""

problems = []
notes = []


def check_over(tag, label):
    res = page.evaluate(OVERFLOW_JS)
    ok = res["docOverflow"] <= 0 and res["bodyOverflow"] <= 0 and not res["culprits"]
    print(f"  [{label}] overflow doc={res['docOverflow']} body={res['bodyOverflow']} culprits={len(res['culprits'])}")
    if not ok:
        problems.append((tag, label, res))
    return ok


with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox"])
    for name, w, h, dsf in VIEWPORTS:
        ctx = browser.new_context(viewport={"width": w, "height": h},
                                  device_scale_factor=dsf,
                                  is_mobile=(name == "iphone"),
                                  has_touch=True,
                                  locale="ko-KR")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)

        print(f"\n=== {name} {w}x{h} ===")
        page.goto(PAGE)
        page.wait_for_timeout(500)

        # ---------------- TAB 1 : GCD ----------------
        check_over(name, "gcd/initial")
        page.click('#btnFindAll')
        page.wait_for_timeout(2200)
        g = page.evaluate("""() => ({
            chips: [...document.querySelectorAll('#cdChips .chip')].map(c => c.textContent.trim()),
            result: document.querySelector('#cdResult').textContent.trim(),
            verdict: document.querySelector('#gcdVerdict').textContent.trim(),
            knifes: document.querySelectorAll('#knives .knife').length,
            cellsA: document.querySelectorAll('#barA .cell').length,
            cellsB: document.querySelectorAll('#barB .cell').length,
            rem: document.querySelectorAll('#barB .cell.rem').length,
            scaleA: document.querySelector('#barA').style.transform
        })""")
        print("  gcd:", json.dumps(g, ensure_ascii=False))
        if g["chips"] != ["1", "2", "3", "6👑"]:
            problems.append((name, "gcd chips", g["chips"]))
        if "최대공약수는6" not in g["result"].replace(" ", ""):
            problems.append((name, "gcd result", g["result"]))
        if g["cellsA"] != 12 or g["cellsB"] != 18:
            problems.append((name, "gcd cells", g))
        check_over(name, "gcd/after-findall")

        # knife with remainder (e.g. 7 -> 12=7+5, 18=14+4)
        page.click('#knives .knife[data-k="7"]')
        page.wait_for_timeout(700)
        r7 = page.evaluate("""() => ({
            remA: document.querySelectorAll('#barA .cell.rem').length,
            remB: document.querySelectorAll('#barB .cell.rem').length,
            tagA: document.querySelector('#remTagA').hidden ? null : document.querySelector('#remTagA').textContent,
            verdict: document.querySelector('#gcdVerdict').textContent.replace(/\\s+/g, ' ').trim()
        })""")
        print("  gcd/knife7:", json.dumps(r7, ensure_ascii=False))
        if r7["remA"] != 5 or r7["remB"] != 4:
            problems.append((name, "gcd remainder cells", r7))
        if not r7["tagA"]:
            problems.append((name, "gcd remainder tag", r7))
        check_over(name, "gcd/knife7")

        if name == "iphone":
            page.click('#knives .knife[data-k="6"]')
            page.wait_for_timeout(900)
            page.evaluate("window.scrollTo(0,0)")
            page.wait_for_timeout(350)
            page.screenshot(path=str(OUT / "doha_math_gcd.png"), full_page=True)

        # ---------------- TAB 2 : LCM ----------------
        page.click('.tab[data-tab="lcm"]')
        page.wait_for_timeout(600)
        check_over(name, "lcm/initial")
        # 4와 6 -> 윗줄 3개(12), 아랫줄 2개(12)
        page.click('#btnAddA'); page.wait_for_timeout(260)
        page.click('#btnAddA'); page.wait_for_timeout(260)
        mid = page.evaluate("""() => ({a: lenA.textContent, b: lenB.textContent,
            meet: document.querySelector('#lcmBanner').textContent.replace(/\\s+/g,' ').trim()})""")
        print("  lcm/after +2A:", json.dumps(mid, ensure_ascii=False))
        page.click('#btnAddB'); page.wait_for_timeout(700)
        meet = page.evaluate("""() => ({
            a: document.querySelector('#lenA').textContent,
            b: document.querySelector('#lenB').textContent,
            banner: document.querySelector('#lcmBanner').textContent.replace(/\\s+/g,' ').trim(),
            line: document.querySelector('#meetLine').classList.contains('on'),
            mul: [...document.querySelectorAll('#multiples .mtick.common')].map(t=>t.textContent),
            result: document.querySelector('#lcmResult').textContent.replace(/\\s+/g,' ').trim()
        })""")
        print("  lcm/meet:", json.dumps(meet, ensure_ascii=False))
        if meet["a"] != "12" or meet["b"] != "12":
            problems.append((name, "lcm meet lengths", meet))
        if "최소공배수 12" not in meet["banner"]:
            problems.append((name, "lcm banner", meet))
        if not meet["line"]:
            problems.append((name, "lcm meetline", meet))
        check_over(name, "lcm/meet")

        # auto mode on a fresh pair (3과 5)
        page.click('#lcmPresets .preset[data-a="3"]')
        page.wait_for_timeout(300)
        page.click('#btnAuto')
        page.wait_for_timeout(9000)
        auto = page.evaluate("""() => ({
            a: document.querySelector('#lenA').textContent,
            b: document.querySelector('#lenB').textContent,
            btn: document.querySelector('#btnAuto').textContent.trim(),
            banner: document.querySelector('#lcmBanner').textContent.replace(/\\s+/g,' ').trim()
        })""")
        print("  lcm/auto 3&5:", json.dumps(auto, ensure_ascii=False))
        if auto["a"] != "15" or auto["b"] != "15":
            problems.append((name, "lcm auto meet", auto))
        check_over(name, "lcm/auto")

        if name == "iphone":
            page.click('#lcmPresets .preset[data-a="4"]')
            page.wait_for_timeout(300)
            page.click('#btnAddA'); page.wait_for_timeout(250)
            page.click('#btnAddA'); page.wait_for_timeout(250)
            page.click('#btnAddB'); page.wait_for_timeout(1000)
            page.evaluate("window.scrollTo(0,0)")
            page.wait_for_timeout(350)
            page.screenshot(path=str(OUT / "doha_math_lcm.png"), full_page=True)

        # ---------------- TAB 3 : QUIZ ----------------
        page.click('.tab[data-tab="quiz"]')
        page.wait_for_timeout(600)
        check_over(name, "quiz/initial")
        if name == "iphone":
            page.evaluate("window.scrollTo(0,0)")
            page.wait_for_timeout(300)
            page.screenshot(path=str(OUT / "doha_math_quiz.png"), full_page=True)

        def answer_all(correct=True):
            for step in range(3):
                page.wait_for_selector("#qChoices .choice", timeout=5000)
                ans = page.evaluate("""() => {
                    const q = window.__qq;
                    return null;
                }""")
                # click the correct answer by reading the praise target: try each until right
                btns = page.query_selector_all("#qChoices .choice")
                clicked = False
                for b in btns:
                    if correct:
                        b.click()
                        page.wait_for_timeout(220)
                        if page.eval_on_selector_all("#qFeed .fb.ok", "els => els.length"):
                            clicked = True
                            break
                        # wrong -> keep going? disabled now; break out and use next
                        break
                    else:
                        b.click()
                        page.wait_for_timeout(200)
                        break
                nxt = page.query_selector("#btnNextQ")
                if nxt and nxt.is_visible():
                    nxt.click()
                    page.wait_for_timeout(320)

        # answer correctly by brute force: click, check, retry other options on wrong
        for step in range(3):
            page.wait_for_selector("#qChoices .choice", timeout=5000)
            done = False
            for _ in range(4):
                btns = page.query_selector_all("#qChoices .choice:not([disabled])")
                if not btns:
                    break
                btns[0].click()
                page.wait_for_timeout(260)
                if page.eval_on_selector_all("#qFeed .fb.ok", "els => els.length"):
                    done = True
                    break
            if not done:
                problems.append((name, "quiz could not answer", step))
                break
            nxt = page.query_selector("#btnNextQ")
            if nxt and nxt.is_visible():
                nxt.click()
                page.wait_for_timeout(350)

        end = page.evaluate("""() => ({
            end: !!document.querySelector('#endCard'),
            stars: document.querySelector('#qStars').textContent.trim(),
            text: (document.querySelector('#endCard')||{}).textContent
        })""")
        print("  quiz/end:", json.dumps({k: (v[:60] if isinstance(v, str) else v) for k, v in end.items()}, ensure_ascii=False))
        if not end["end"]:
            problems.append((name, "quiz end card", end))
        if end["stars"] != "⭐ 3":
            problems.append((name, "quiz stars", end))
        check_over(name, "quiz/end")

        # 다시 풀기
        page.click('#endCard .primary-btn')
        page.wait_for_timeout(500)
        again = page.evaluate("() => document.querySelectorAll('#qChoices .choice').length")
        print("  quiz/restart choices:", again)
        if again == 0:
            problems.append((name, "quiz restart", again))

        # ---- stress : 가장 큰 수 / 잘게 자르기 / 긴 최소공배수 ----
        page.click('.tab[data-tab="gcd"]'); page.wait_for_timeout(400)
        page.evaluate("""() => {
            const a = document.querySelector('#sliderA'), b = document.querySelector('#sliderB');
            a.value = 24; a.dispatchEvent(new Event('input', {bubbles:true}));
            b.value = 23; b.dispatchEvent(new Event('input', {bubbles:true}));
        }""")
        page.wait_for_timeout(500)
        page.click('#knives .knife[data-k="1"]'); page.wait_for_timeout(900)
        stress1 = page.evaluate("""() => ({cells: document.querySelectorAll('#barA .cell').length,
            sec: document.querySelectorAll('#barA .cell.rem').length,
            tw: document.querySelector('#barA').getBoundingClientRect().width,
            stageW: document.querySelector('#barA').parentElement.parentElement.clientWidth})""")
        print("  gcd/stress 24&23 knife1:", json.dumps(stress1, ensure_ascii=False))
        if stress1["tw"] > stress1["stageW"] + 1:
            problems.append((name, "gcd stress bar wider than stage", stress1))
        check_over(name, "gcd/stress")
        page.click('#knives .knife[data-k="23"]'); page.wait_for_timeout(900)
        check_over(name, "gcd/stress knife23")

        page.click('.tab[data-tab="lcm"]'); page.wait_for_timeout(400)
        page.evaluate("""() => {
            const a = document.querySelector('#sliderLA'), b = document.querySelector('#sliderLB');
            a.value = 11; a.dispatchEvent(new Event('input', {bubbles:true}));
            b.value = 12; b.dispatchEvent(new Event('input', {bubbles:true}));
        }""")
        page.wait_for_timeout(500)
        for _ in range(40):
            st = page.evaluate("() => [ +document.querySelector('#lenA').textContent, +document.querySelector('#lenB').textContent ]")
            if st[0] == st[1]:
                break
            page.click('#btnAddA' if st[0] < st[1] else '#btnAddB')
            page.wait_for_timeout(80)
        page.wait_for_timeout(500)
        stress2 = page.evaluate("""() => ({a: document.querySelector('#lenA').textContent,
            b: document.querySelector('#lenB').textContent,
            scrollW: document.querySelector('#lcmScroll').scrollWidth,
            clientW: document.querySelector('#lcmScroll').clientWidth,
            banner: document.querySelector('#lcmBanner').textContent.replace(/\\s+/g,' ').trim()})""")
        print("  lcm/stress 11&12:", json.dumps(stress2, ensure_ascii=False))
        if stress2["a"] != "132" or stress2["b"] != "132":
            problems.append((name, "lcm stress meet", stress2))
        check_over(name, "lcm/stress")

        if errors:
            print("  !! JS ERRORS:")
            for e in errors[:10]:
                print("    ", e)
            problems.append((name, "js errors", errors[:10]))
        else:
            print("  JS errors: 0")
        ctx.close()
    browser.close()

print("\n================ RESULT ================")
if problems:
    print(f"FAIL — {len(problems)} problem(s)")
    for pr in problems:
        print(" *", pr[0], "|", pr[1], "|", json.dumps(pr[2], ensure_ascii=False)[:400])
    sys.exit(1)
print("PASS — 3 tabs, 0px horizontal overflow, 0 JS errors, interactions OK")
