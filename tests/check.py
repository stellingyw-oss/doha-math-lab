#!/usr/bin/env python3
"""
도하 수학 실험실 v1.1 — 로컬 화면 검증
  iPhone 390x844 (세로) / iPad 1024x768 (가로) 에서 3개 탭 모두
  · 새 설명 문구 / 한 조각 크기 / 크기·개수 분리 판정 / 남은 칸 흔들기
  · 예측 먼저 / 누적 숫자 / 자동 잠금 / 처음 만난 곳 표시
  · 쉬움·보통·도전 3문제 / 오답 시 정답 비공개 + 그림 힌트 / 별·칭호
  · 소리 토글 / iPad 2단 레이아웃 / 가로 넘침 0px / JS 오류 0건
스크린샷: downloads/2026-11-30/doha_math_v11_{gcd,lcm,ipad}.png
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
    ("iphone", 390, 844, 3, True),
    ("ipad", 1024, 768, 2, False),
]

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
    if (el.closest('.fx')) return;             // 축하 파티클 (화면 밖 장식)
    if (el.closest('.track-scroll')) return;   // 레고 트랙은 스크롤 컨테이너
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return;
    if (r.right > window.innerWidth + 0.6 || r.left < -0.6) {
      if (!scrollable(el)) {
        out.culprits.push({
          tag: el.tagName.toLowerCase(),
          cls: (el.className && el.className.toString().slice(0, 60)) || '',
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

# 8문제 은행의 정답 (문제 문구 일부 -> 정답) : 테스트가 정답을 알기 위해
ANSWERS = [
    ("12칸과 18칸을 남김없이", "6"),
    ("레고 4칸짜리랑 6칸짜리", "12"),
    ("최대공약수는 두 수를", "작아져"),
    ("8과 12의 최대공약수", "4"),
    ("6과 8의 최소공배수", "24"),
    ("사과 12개, 귤 18개", "6"),
    ("3일마다 오는 버스", "12"),
    ("12와 18을 똑같이 나누는", "4"),
]


def answer_for(prompt):
    for key, val in ANSWERS:
        if key in prompt:
            return val
    return None


def norm(s):
    return " ".join((s or "").split())


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        for name, w, h, dsf, mobile in VIEWPORTS:
            ctx = browser.new_context(viewport={"width": w, "height": h},
                                      device_scale_factor=dsf,
                                      is_mobile=mobile,
                                      has_touch=True,
                                      locale="ko-KR")
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
            page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)

            print(f"\n=== {name} {w}x{h} ===")
            page.goto(PAGE)
            page.wait_for_timeout(600)

            def over(label):
                res = page.evaluate(OVERFLOW_JS)
                ok = res["docOverflow"] <= 0 and res["bodyOverflow"] <= 0 and not res["culprits"]
                print(f"  [{label}] overflow doc={res['docOverflow']} body={res['bodyOverflow']} culprits={len(res['culprits'])}")
                if not ok:
                    problems.append((name, "overflow/" + label, res))
                return ok

            # ---------- 공통 : 소리 토글 ----------
            snd0 = page.evaluate("""() => ({
                pressed: document.querySelector('#btnSound').getAttribute('aria-pressed'),
                ico: document.querySelector('#soundIco').textContent
            })""")
            page.click('#btnSound')
            page.wait_for_timeout(200)
            snd1 = page.evaluate("""() => ({
                pressed: document.querySelector('#btnSound').getAttribute('aria-pressed'),
                ico: document.querySelector('#soundIco').textContent,
                ls: localStorage.getItem('doha-sound')
            })""")
            page.click('#btnSound')
            page.wait_for_timeout(200)
            snd2 = page.evaluate("""() => ({
                pressed: document.querySelector('#btnSound').getAttribute('aria-pressed'),
                ico: document.querySelector('#soundIco').textContent
            })""")
            print("  sound:", snd0, snd1, snd2)
            if snd0["pressed"] != "true" or snd0["ico"] != "🔊":
                problems.append((name, "sound initial", snd0))
            if snd1["pressed"] != "false" or snd1["ico"] != "🔇" or snd1["ls"] != "off":
                problems.append((name, "sound off toggle", snd1))
            if snd2["pressed"] != "true" or snd2["ico"] != "🔊":
                problems.append((name, "sound back on", snd2))

            # ---------- 상단 설명 문구 ----------
            why = norm(page.inner_text('.why'))
            print("  why:", why)
            if "둘 다 남김없이 자르는 조각 중 가장 큰 것" not in why:
                problems.append((name, "why gcd text", why))
            if "두 줄이 만나는 곳 중 가장 먼저(가장 작은) 곳" not in why:
                problems.append((name, "why lcm text", why))
            if "이름이 반대 같아서" in why:
                problems.append((name, "old why text still present", why))

            body_text = page.evaluate("() => document.body.innerText")
            if "칼 크기" in body_text:
                problems.append((name, "old term 칼 크기 present", "found"))
            if "쌓기" in body_text:
                problems.append((name, "old term 쌓기 present", "found"))

            # ---------- TAB 1 : GCD ----------
            over("gcd/initial")
            g0 = page.evaluate("""() => ({
                knives: document.querySelectorAll('#knives .knife').length,
                head: document.querySelector('#panel-gcd').innerText.includes('한 조각 크기'),
                verdict: document.querySelector('#gcdVerdict').innerText,
                termsLocked: document.querySelector('#termsCard').classList.contains('locked'),
                cellsA: document.querySelectorAll('#barA .cell').length,
                cellsB: document.querySelectorAll('#barB .cell').length
            })""")
            print("  gcd initial:", json.dumps(g0, ensure_ascii=False))
            if g0["knives"] != 12:
                problems.append((name, "gcd piece sizes", g0))
            if not g0["head"]:
                problems.append((name, "gcd 한 조각 크기 label", g0))
            if not g0["termsLocked"]:
                problems.append((name, "gcd terms should start locked", g0))
            if g0["cellsA"] != 12 or g0["cellsB"] != 18:
                problems.append((name, "gcd cells", g0))

            # 6칸씩 -> 위 2조각, 아래 3조각
            page.click('#knives .knife[data-k="6"]')
            page.wait_for_timeout(900)
            g6 = page.evaluate("""() => ({
                verdict: document.querySelector('#gcdVerdict').innerText,
                ok: !!document.querySelector('#gcdVerdict .vbig.good'),
                termsLocked: document.querySelector('#termsCard').classList.contains('locked'),
                termsVisible: !document.querySelector('#termsBody').classList.contains('hidden'),
                chips: [...document.querySelectorAll('#cdChips .chip')].map(c => c.innerText.trim()),
                cd: document.querySelector('#cdResult').innerText,
                rem: document.querySelectorAll('#barA .cell.rem').length + document.querySelectorAll('#barB .cell.rem').length
            })""")
            print("  gcd/6:", json.dumps(g6, ensure_ascii=False))
            v6 = norm(g6["verdict"])
            if "6칸씩 → 위 2조각, 아래 3조각 — 딱 맞아!" not in v6:
                problems.append((name, "gcd verdict 6", v6))
            if not g6["ok"]:
                problems.append((name, "gcd good bubble", g6))
            if g6["termsLocked"] or not g6["termsVisible"]:
                problems.append((name, "gcd terms unlock", g6))
            if "6" not in "".join(g6["chips"]):
                problems.append((name, "gcd chips", g6["chips"]))
            if "최대공약수" not in norm(g6["cd"]):
                problems.append((name, "gcd 최대공약수 용어", g6["cd"]))
            if g6["rem"] != 0:
                problems.append((name, "gcd rem cells at 6", g6))
            over("gcd/after-6")

            # 7칸씩 -> 5칸 / 4칸 남음 + 흔들기
            page.click('#knives .knife[data-k="7"]')
            page.wait_for_timeout(900)
            g7 = page.evaluate("""() => ({
                verdict: document.querySelector('#gcdVerdict').innerText,
                bad: !!document.querySelector('#gcdVerdict .vbig.bad'),
                remA: document.querySelectorAll('#barA .cell.rem').length,
                remB: document.querySelectorAll('#barB .cell.rem').length,
                tagA: document.querySelector('#remTagA').hidden ? null : document.querySelector('#remTagA').innerText,
                tagAAnim: document.querySelector('#remTagA') ? getComputedStyle(document.querySelector('#remTagA')).animationName : null,
                cellAnim: document.querySelector('#barA .cell.rem') ? getComputedStyle(document.querySelector('#barA .cell.rem')).animationName : null
            })""")
            print("  gcd/7:", json.dumps(g7, ensure_ascii=False))
            v7 = norm(g7["verdict"])
            if g7["remA"] != 5 or g7["remB"] != 4:
                problems.append((name, "gcd remainder cells", g7))
            if "5칸, 4칸 남았어!" not in v7:
                problems.append((name, "gcd remainder text", v7))
            if not g7["tagA"] or "5칸 남았어" not in g7["tagA"]:
                problems.append((name, "gcd rem tag", g7))
            if g7["cellAnim"] != "remShake":
                problems.append((name, "gcd rem shake animation", g7))
            over("gcd/knife7")

            # 크기 전부 맞춰 보기
            page.click('#btnFindAll')
            page.wait_for_timeout(2600)
            ga = page.evaluate("""() => ({
                chips: [...document.querySelectorAll('#cdChips .chip')].map(c => c.innerText.replace(/\\s+/g,'')),
                best: [...document.querySelectorAll('#cdChips .chip.best')].map(c => c.innerText.replace(/\\s+/g,'')),
                verdict: document.querySelector('#gcdVerdict').innerText,
                active: (document.querySelector('#knives .knife.active')||{}).dataset ? document.querySelector('#knives .knife.active').dataset.k : null
            })""")
            print("  gcd/findall:", json.dumps(ga, ensure_ascii=False))
            if ga["chips"][:3] != ["1", "2", "3"] or "6👑" not in ga["chips"]:
                problems.append((name, "gcd findall chips", ga["chips"]))
            if "6👑" not in ga["best"]:
                problems.append((name, "gcd best chip", ga["best"]))
            if ga["active"] != "6":
                problems.append((name, "gcd findall active", ga["active"]))
            over("gcd/findall")

            # 처음부터
            page.click('#btnGcdReset')
            page.wait_for_timeout(700)
            gr = page.evaluate("""() => ({
                active: document.querySelectorAll('#knives .knife.active').length,
                idle: !!document.querySelector('#gcdVerdict .vbig.idle'),
                cellsA: document.querySelectorAll('#barA .cell').length
            })""")
            print("  gcd/reset:", json.dumps(gr, ensure_ascii=False))
            if gr["active"] != 0 or not gr["idle"] or gr["cellsA"] != 12:
                problems.append((name, "gcd reset", gr))
            over("gcd/reset")

            if name == "iphone":
                page.click('#knives .knife[data-k="6"]')
                page.wait_for_timeout(1000)
                page.evaluate("window.scrollTo(0,0)")
                page.wait_for_timeout(400)
                page.screenshot(path=str(OUT / "doha_math_v11_gcd.png"), full_page=True)

            # ---------- TAB 2 : LCM ----------
            page.click('.tab[data-tab="lcm"]')
            page.wait_for_timeout(700)
            over("lcm/initial")
            l0 = page.evaluate("""() => ({
                guesses: [...document.querySelectorAll('#lcmGuess .gchip')].map(c => +c.dataset.v),
                addDisabled: document.querySelector('#btnAddA').disabled && document.querySelector('#btnAddB').disabled,
                autoDisabled: document.querySelector('#btnAuto').disabled,
                blocksA: document.querySelectorAll('#blocksA .lego').length,
                blocksB: document.querySelectorAll('#blocksB .lego').length,
                banner: document.querySelector('#lcmBanner').innerText
            })""")
            print("  lcm initial:", json.dumps(l0, ensure_ascii=False))
            if len(l0["guesses"]) != 4 or 12 not in l0["guesses"]:
                problems.append((name, "lcm guess candidates", l0["guesses"]))
            if not l0["addDisabled"]:
                problems.append((name, "lcm attach should wait for prediction", l0))
            if not l0["autoDisabled"]:
                problems.append((name, "lcm auto should start disabled", l0))

            # 예측 선택 -> 블록 붙이기 가능
            page.click('#lcmGuess .gchip[data-v="12"]')
            page.wait_for_timeout(350)
            l1 = page.evaluate("""() => ({
                addDisabled: document.querySelector('#btnAddA').disabled,
                autoDisabled: document.querySelector('#btnAuto').disabled,
                fb: document.querySelector('#guessFb').innerText,
                on: document.querySelectorAll('#lcmGuess .gchip.on').length
            })""")
            print("  lcm/predict:", json.dumps(l1, ensure_ascii=False))
            if l1["addDisabled"]:
                problems.append((name, "lcm attach after prediction", l1))
            if not l1["autoDisabled"]:
                problems.append((name, "lcm auto before manual try", l1))
            if "12" not in l1["fb"] or l1["on"] != 1:
                problems.append((name, "lcm guess feedback", l1))

            # 첫 블록 -> 자동 활성
            page.click('#btnAddA')
            page.wait_for_timeout(450)
            l2 = page.evaluate("""() => ({
                autoDisabled: document.querySelector('#btnAuto').disabled,
                lenA: document.querySelector('#lenA').textContent,
                nums: [...document.querySelectorAll('#blocksA .lego .num')].map(n => n.textContent)
            })""")
            print("  lcm/first block:", json.dumps(l2, ensure_ascii=False))
            if l2["autoDisabled"]:
                problems.append((name, "lcm auto after manual try", l2))
            if l2["lenA"] != "4" or l2["nums"] != ["4"]:
                problems.append((name, "lcm cumulative number", l2))

            # 12에서 만나기 : A 3개(12), B 2개(12)
            page.click('#btnAddA'); page.wait_for_timeout(320)
            page.click('#btnAddA'); page.wait_for_timeout(320)
            page.click('#btnAddB'); page.wait_for_timeout(320)
            page.click('#btnAddB'); page.wait_for_timeout(900)
            meet = page.evaluate("""() => ({
                lenA: document.querySelector('#lenA').textContent,
                lenB: document.querySelector('#lenB').textContent,
                numsA: [...document.querySelectorAll('#blocksA .lego .num')].map(n => n.textContent),
                numsB: [...document.querySelectorAll('#blocksB .lego .num')].map(n => n.textContent),
                meet: document.querySelector('#meetLine').classList.contains('on'),
                banner: document.querySelector('#lcmBanner').innerText,
                fb: document.querySelector('#guessFb').innerText,
                scrollW: document.querySelector('#lcmScroll').scrollWidth,
                clientW: document.querySelector('#lcmScroll').clientWidth
            })""")
            print("  lcm/meet:", json.dumps(meet, ensure_ascii=False))
            if meet["lenA"] != "12" or meet["lenB"] != "12":
                problems.append((name, "lcm meet lengths", meet))
            if meet["numsA"] != ["4", "8", "12"] or meet["numsB"] != ["6", "12"]:
                problems.append((name, "lcm cumulative numbers", meet))
            if not meet["meet"]:
                problems.append((name, "lcm meetline", meet))
            if "최소공배수 12" not in norm(meet["banner"]):
                problems.append((name, "lcm banner", meet["banner"]))
            if "예상 맞았어" not in norm(meet["fb"]):
                problems.append((name, "lcm guess result", meet["fb"]))
            over("lcm/meet")

            if name == "iphone":
                page.evaluate("window.scrollTo(0,0)")
                page.wait_for_timeout(400)
                page.screenshot(path=str(OUT / "doha_math_v11_lcm.png"), full_page=True)

            # 자동 모드 (3과 5)
            page.click('#lcmPresets .preset[data-a="3"]')
            page.wait_for_timeout(400)
            page.click('#lcmGuess .gchip')  # 아무 예상이나
            page.wait_for_timeout(250)
            page.click('#btnAddB')
            page.wait_for_timeout(300)
            page.click('#btnAuto')
            page.wait_for_timeout(9000)
            auto = page.evaluate("""() => ({
                a: document.querySelector('#lenA').textContent,
                b: document.querySelector('#lenB').textContent,
                btn: document.querySelector('#btnAuto').innerText.trim(),
                banner: document.querySelector('#lcmBanner').innerText
            })""")
            print("  lcm/auto 3&5:", json.dumps(auto, ensure_ascii=False))
            if auto["a"] != "15" or auto["b"] != "15":
                problems.append((name, "lcm auto meet", auto))
            over("lcm/auto")

            # 스트레스 : 11과 12 (132)
            page.evaluate("""() => {
                const a = document.querySelector('#sliderLA'), b = document.querySelector('#sliderLB');
                a.value = 11; a.dispatchEvent(new Event('input', {bubbles:true}));
                b.value = 12; b.dispatchEvent(new Event('input', {bubbles:true}));
            }""")
            page.wait_for_timeout(500)
            page.click('#lcmGuess .gchip')
            page.wait_for_timeout(300)
            for _ in range(40):
                st = page.evaluate("() => [ +document.querySelector('#lenA').textContent, +document.querySelector('#lenB').textContent ]")
                if st[0] == st[1] and st[0] > 0:
                    break
                page.click('#btnAddA' if st[0] <= st[1] else '#btnAddB')
                page.wait_for_timeout(90)
            page.wait_for_timeout(600)
            stress = page.evaluate("""() => ({
                a: document.querySelector('#lenA').textContent,
                b: document.querySelector('#lenB').textContent,
                numsA: [...document.querySelectorAll('#blocksA .lego .num')].map(n => n.textContent).slice(-3),
                scrollW: document.querySelector('#lcmScroll').scrollWidth,
                clientW: document.querySelector('#lcmScroll').clientWidth,
                banner: document.querySelector('#lcmBanner').innerText
            })""")
            print("  lcm/stress 11&12:", json.dumps(stress, ensure_ascii=False))
            if stress["a"] != "132" or stress["b"] != "132":
                problems.append((name, "lcm stress meet", stress))
            if stress["numsA"][-1] != "132":
                problems.append((name, "lcm stress cumulative", stress))
            over("lcm/stress")

            # ---------- TAB 3 : QUIZ ----------
            page.click('.tab[data-tab="quiz"]')
            page.wait_for_timeout(700)
            over("quiz/initial")

            levels = []
            for step in range(3):
                page.wait_for_selector("#qChoices .choice", timeout=6000)
                lv = page.evaluate("""() => ({
                    level: document.querySelector('#qLevel').innerText,
                    count: document.querySelector('#qCount').innerText,
                    prompt: document.querySelector('#qPrompt').innerText,
                    choices: [...document.querySelectorAll('#qChoices .choice')].map(b => b.dataset.val),
                    hint: document.querySelector('#qHint').innerText
                })""")
                print(f"  quiz q{step+1}:", json.dumps({k: lv[k] for k in ('level', 'count', 'choices')}, ensure_ascii=False))
                levels.append(lv["level"])
                if len(lv["choices"]) < 3:
                    problems.append((name, f"quiz choices q{step+1}", lv))

                ans = answer_for(lv["prompt"])
                if ans is None or ans not in lv["choices"]:
                    problems.append((name, f"quiz answer map q{step+1}", {"p": lv["prompt"], "c": lv["choices"], "a": ans}))
                    break

                # 일부러 한 번 틀리기 (첫 문제)
                if step == 0:
                    wrong = next(c for c in lv["choices"] if c != ans)
                    page.click(f'#qChoices .choice[data-val="{wrong}"]')
                    page.wait_for_timeout(450)
                    w = page.evaluate("""() => ({
                        fb: document.querySelector('#qFeed .fb').innerText,
                        cls: document.querySelector('#qFeed .fb').className,
                        pulse: document.querySelector('#qHint').classList.contains('pulse'),
                        disabled: document.querySelectorAll('#qChoices .choice:disabled').length,
                        mark: document.querySelector('#qChoices .choice.wrong .cmark') ? document.querySelector('#qChoices .choice.wrong .cmark').textContent : null
                    })""")
                    print("  quiz/wrong:", json.dumps(w, ensure_ascii=False))
                    if "no" not in w["cls"] or "비밀" not in w["fb"]:
                        problems.append((name, "quiz wrong hides answer", w))
                    if not w["pulse"]:
                        problems.append((name, "quiz hint pulse on wrong", w))
                    if w["disabled"] != 1:
                        problems.append((name, "quiz wrong choice disabled", w))
                    before = norm(page.inner_text('#qHint'))
                    page.click('#qHint')
                    page.wait_for_timeout(450)
                    after = norm(page.inner_text('#qHint'))
                    print("  quiz/hint tap:", after[:130])
                    if before == after:
                        problems.append((name, "quiz hint tap changed nothing", after))
                    over("quiz/hint-tapped")
                    # 힌트를 다시 만졌을 때 그림이 한 단계 더 진행되는지
                    page.click('#qHint')
                    page.wait_for_timeout(400)
                    after2 = norm(page.inner_text('#qHint'))
                    if after2 == after:
                        problems.append((name, "quiz hint second tap", after2))

                page.click(f'#qChoices .choice[data-val="{ans}"]')
                page.wait_for_timeout(400)
                ok = page.eval_on_selector_all("#qFeed .fb.ok", "els => els.length")
                if not ok:
                    problems.append((name, f"quiz correct answer rejected q{step+1}", ans))
                    break
                marks = page.evaluate("() => document.querySelectorAll('#qChoices .choice.right .cmark').length")
                if marks != 1:
                    problems.append((name, "quiz right mark", marks))
                nxt = page.query_selector("#btnNextQ")
                if nxt and nxt.is_visible():
                    nxt.click()
                    page.wait_for_timeout(450)

            end = page.evaluate("""() => ({
                end: !!document.querySelector('#endCard'),
                stars: document.querySelector('#qStars').innerText,
                titles: [...document.querySelectorAll('#qTitles .title')].map(t => t.innerText),
                text: (document.querySelector('#endCard')||{}).innerText || ''
            })""")
            print("  quiz/end:", json.dumps(end, ensure_ascii=False))
            if not end["end"]:
                problems.append((name, "quiz end card", end))
            if end["stars"] != "⭐ 3":
                problems.append((name, "quiz stars", end["stars"]))
            if len(end["titles"]) < 1:
                problems.append((name, "quiz titles", end))
            over("quiz/end")

            # iPad : 그림 왼쪽 · 설명/조작 오른쪽 2단
            if name == "ipad":
                page.click('.tab[data-tab="gcd"]')
                page.wait_for_timeout(600)
                lay = page.evaluate("""() => {
                    const lab = document.querySelector('#panel-gcd .lab');
                    const pic = document.querySelector('#panel-gcd .pic');
                    const side = document.querySelector('#panel-gcd .side');
                    const pr = pic.getBoundingClientRect(), sr = side.getBoundingClientRect();
                    return {
                        cols: getComputedStyle(lab).gridTemplateColumns,
                        display: getComputedStyle(lab).display,
                        picRight: Math.round(pr.right), picW: Math.round(pr.width),
                        sideLeft: Math.round(sr.left), sideW: Math.round(sr.width)
                    };
                }""")
                print("  ipad layout:", json.dumps(lay, ensure_ascii=False))
                cols = lay["cols"].split()
                if lay["display"] != "grid" or len(cols) != 2:
                    problems.append((name, "ipad two-column", lay))
                if lay["picRight"] > lay["sideLeft"] + 1:
                    problems.append((name, "ipad picture not left of side", lay))
                over("ipad/gcd")

                page.click('.tab[data-tab="lcm"]')
                page.wait_for_timeout(600)
                page.click('#lcmPresets .preset[data-a="4"]')
                page.wait_for_timeout(400)
                over("ipad/lcm")
                page.click('#lcmGuess .gchip[data-v="12"]')
                page.wait_for_timeout(200)
                page.click('#btnAddA'); page.wait_for_timeout(220)
                page.click('#btnAddA'); page.wait_for_timeout(220)
                page.click('#btnAddA'); page.wait_for_timeout(220)
                page.click('#btnAddB'); page.wait_for_timeout(220)
                page.click('#btnAddB'); page.wait_for_timeout(700)
                over("ipad/lcm-meet")
                page.click('.tab[data-tab="gcd"]')
                page.wait_for_timeout(600)
                page.click('#knives .knife[data-k="6"]')
                page.wait_for_timeout(1000)
                page.evaluate("window.scrollTo(0,0)")
                page.wait_for_timeout(400)
                page.screenshot(path=str(OUT / "doha_math_v11_ipad.png"), full_page=False)

            if errors:
                print("  !! JS ERRORS:")
                for e in errors[:10]:
                    print("    ", e)
                problems.append((name, "js errors", errors[:10]))
            else:
                print("  JS errors: 0")
            ctx.close()
        browser.close()


run()

print("\n================ RESULT ================")
if problems:
    print(f"FAIL — {len(problems)} problem(s)")
    for pr in problems:
        print(" *", pr[0], "|", pr[1], "|", json.dumps(pr[2], ensure_ascii=False)[:500])
    sys.exit(1)
print("PASS — v1.1 3 tabs · 0px horizontal overflow · 0 JS errors · new copy/prediction/cumulative numbers/levels/sound/2-column OK")
