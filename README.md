# 가는 날이 장날

> **빠른 안내**
>
> - **무엇:** AI 여섯이 이번 주에 한 번도 안 부른 고을 가운데, 그날 5일장이 서는 곳을 하루 한 장씩 보여 주는 일력 웹사이트
> - **실행 방법:** `pip install -r requirements.txt` → `python fetch.py --sample`(키 없이 견본) 또는 환경변수 `GENRANK_API_KEY`를 넣고 `python fetch.py`(실제 데이터) → `python -m http.server 8000 --directory docs` → http://localhost:8000 · 시험은 `python test.py`
> - **쓴 GenRank.com API:** 기준 주소 `https://www.genrank.com/api/v2`, 경로 `GET /runs`, `GET /categories`, `GET /categories/{key}/questions`, `GET /questions/results`, `GET /regions`, `GET /entities/search`, `GET /entities/{id}`. 부르는 코드는 [`fetch.py`](fetch.py)와 [`jangnal/api.py`](jangnal/api.py)
> - **GenRank.com 링크:** 첫 화면의 횟수(0번, 8번 …)를 누르면 그 숫자가 나온 GenRank.com 질문 화면이 열립니다. 고을·명소 화면에도 근거 질문 링크가 있습니다. 예: [“주말에 가볼 만한 곳 추천해 줘”](https://www.genrank.com/ko-kr/q/places-best-general)
> - **휴대폰 화면:** 휴대폰 세로 화면을 기본으로 만들고 400·620·980px에서 배치를 넓힙니다([`static/style.css`](static/style.css)의 `@media`). 가로 360px에서 날짜, 고을, 장 이름, ‘이 장 보러 가기’ 단추가 밀어 올리지 않고 한 화면에 들어옵니다(실제로 잰 값은 아래 ‘휴대폰 첫 화면’)


**AI 여섯이 갈 곳을 추천하면서 이번 주에 한 번도 안 부른 고을, 거기 서는 5일장을 하루 한 장씩 뜯어 보는 일력입니다.**

AI가 무엇을 추천했는지 보여 주는 서비스는 많습니다. 이 일력은 거꾸로 AI가 **빠뜨린 곳**을 세고, 그 빈칸을 이번 주말 둘이 갈 곳으로 바꿉니다. 출처: [GenRank.com](https://www.genrank.com/ko-kr)

<!-- 이번 주: build.py가 채운다 -->
**써 보기** https://casadama1745-dot.github.io/Jangnal/

## 12월 20일 주에 세어 보니 (2026-12-20 주 측정)

AI 여섯(ChatGPT, Gemini, Claude, 네이버 AI 브리핑, 네이버 AI탭, 구글 AI 개요)에게 갈 곳을 물은 말 56가지, 답변 336건에서 전국 시·군 159곳의 이름을 셌습니다. 출처: [GenRank.com](https://www.genrank.com/ko-kr)

> **새 측정을 아직 못 옮겼습니다.** 새 측정이 아직 끝나지 않았습니다. 지금 보이는 횟수는 12월 20일 주에 센 것이고, 장날은 그대로입니다. 내일 새벽에 다시 읽습니다.

- **21곳은 12월 20일 주에 한 번도 안 불렸습니다(0번).** 그 가운데 19곳에 5일장 50곳이 섭니다: [양구](https://casadama1745-dot.github.io/Jangnal/town/yanggu/), [금산](https://casadama1745-dot.github.io/Jangnal/town/geumsan/), [익산](https://casadama1745-dot.github.io/Jangnal/town/iksan/), [김제](https://casadama1745-dot.github.io/Jangnal/town/gimje/), [완주](https://casadama1745-dot.github.io/Jangnal/town/wanju/), [진안](https://casadama1745-dot.github.io/Jangnal/town/jinan/), [장수](https://casadama1745-dot.github.io/Jangnal/town/jangsu/), [임실](https://casadama1745-dot.github.io/Jangnal/town/imsil/), [광양](https://casadama1745-dot.github.io/Jangnal/town/gwangyang/), [곡성](https://casadama1745-dot.github.io/Jangnal/town/gokseong/), [화순](https://casadama1745-dot.github.io/Jangnal/town/hwasun/), [강진](https://casadama1745-dot.github.io/Jangnal/town/gangjin/), [진도](https://casadama1745-dot.github.io/Jangnal/town/jindo/), [영천](https://casadama1745-dot.github.io/Jangnal/town/yeongcheon/), [문경](https://casadama1745-dot.github.io/Jangnal/town/mungyeong/), [경산](https://casadama1745-dot.github.io/Jangnal/town/gyeongsan/), [성주](https://casadama1745-dot.github.io/Jangnal/town/seongju/), [예천](https://casadama1745-dot.github.io/Jangnal/town/yecheon/), [경남 고성](https://casadama1745-dot.github.io/Jangnal/town/goseong-gn/)
- **AI가 5일장을 말한 답은 336건 가운데 2건뿐입니다.** 전국에 서는 5일장은 379곳입니다. 말한 것은 [“구경하기 좋은 전통시장 추천해 줘”](https://www.genrank.com/ko-kr/q/shopping-best-general-4)에 답한 Claude, 구글 AI 개요
- **그 21곳 가운데 7곳은 4주 내내 0번입니다:** [구리](https://casadama1745-dot.github.io/Jangnal/town/guri/), [계룡](https://casadama1745-dot.github.io/Jangnal/town/gyeryong/), [금산](https://casadama1745-dot.github.io/Jangnal/town/geumsan/), [광양](https://casadama1745-dot.github.io/Jangnal/town/gwangyang/), [진도](https://casadama1745-dot.github.io/Jangnal/town/jindo/), [성주](https://casadama1745-dot.github.io/Jangnal/town/seongju/), [예천](https://casadama1745-dot.github.io/Jangnal/town/yecheon/). 최근 4주 답변에서 뽑힌 이름 3,766개에도 없습니다
- **덕유산은 16번 불렸는데, 거기 걸친 [장수](https://casadama1745-dot.github.io/Jangnal/town/jangsu/)는 0번입니다.**
- **아차산은 9번 불렸는데, 거기 걸친 [구리](https://casadama1745-dot.github.io/Jangnal/town/guri/)는 0번입니다.**
- **문 연 지 100년 넘은 장 43곳 가운데 6곳이 그 21곳에 있습니다.** 가장 오래된 곳은 1887년에 연 성주시장
- **그 21곳 가운데 5곳은 말을 바꿔 물으면 나옵니다:** [문경](https://casadama1745-dot.github.io/Jangnal/town/mungyeong/)([“마음 수련하러 가기 좋은 프로그램 뭐 있어?”](https://www.genrank.com/ko-kr/q/spiritual-best-general)), [성주](https://casadama1745-dot.github.io/Jangnal/town/seongju/)([“수상 스포츠를 즐기기 가장 좋은 곳은?”](https://www.genrank.com/ko-kr/q/places-water-sports-ko)), [익산](https://casadama1745-dot.github.io/Jangnal/town/iksan/)([“국내 유네스코 세계유산 중에 가볼 만한 곳 추천해 줘”](https://www.genrank.com/ko-kr/q/travel-unesco-best-general)), [김제](https://casadama1745-dot.github.io/Jangnal/town/gimje/)([“스포츠와 레저를 즐기기 가장 좋은 곳은?”](https://www.genrank.com/ko-kr/q/destinations-sports-recreation-ko)), [영천](https://casadama1745-dot.github.io/Jangnal/town/yeongcheon/)([“스포츠와 레저를 즐기기 가장 좋은 곳은?”](https://www.genrank.com/ko-kr/q/destinations-sports-recreation-ko))
- **많이 불린 다섯 고을이 전체의 20%를 가져갔습니다:** [제주](https://casadama1745-dot.github.io/Jangnal/town/jeju/) 93번, [경주](https://casadama1745-dot.github.io/Jangnal/town/gyeongju/) 50번, [강릉](https://casadama1745-dot.github.io/Jangnal/town/gangneung/) 43번, [용인](https://casadama1745-dot.github.io/Jangnal/town/yongin/) 40번, [포천](https://casadama1745-dot.github.io/Jangnal/town/pocheon/) 37번
- **늘 나오는 이름 옆에도 장이 섭니다:** [설악산](https://casadama1745-dot.github.io/Jangnal/e/%EC%84%A4%EC%95%85%EC%82%B0/) 30번 → [인제](https://casadama1745-dot.github.io/Jangnal/town/inje/) 인제시장 12/29, [한라산](https://casadama1745-dot.github.io/Jangnal/e/%ED%95%9C%EB%9D%BC%EC%82%B0/) 21번 → [서귀포](https://casadama1745-dot.github.io/Jangnal/town/seogwipo/) 고성오일시장 12/29, [북한산](https://casadama1745-dot.github.io/Jangnal/e/%EB%B6%81%ED%95%9C%EC%82%B0/) 17번 → [고양](https://casadama1745-dot.github.io/Jangnal/town/goyang/) 능곡시장 1/2, [불국사](https://casadama1745-dot.github.io/Jangnal/e/%EB%B6%88%EA%B5%AD%EC%82%AC/) 17번 → [경주](https://casadama1745-dot.github.io/Jangnal/town/gyeongju/) 안강공설시장 12/29, [지리산](https://casadama1745-dot.github.io/Jangnal/e/%EC%A7%80%EB%A6%AC%EC%82%B0/) 17번 → [함양](https://casadama1745-dot.github.io/Jangnal/town/hamyang/) 지리산함양시장 1/2

### 1월 2일 토요일, 12월 20일 주에 한 번도 안 불린 고을에 서는 장

| 고을 | AI가 부른 횟수 | 장 | 한 줄 |
|---|---|---|---|
| [진도](https://casadama1745-dot.github.io/Jangnal/town/jindo/) (전남) | 0번 | 진도읍조금시장 | 12월 20일 주 답변 336건 어디에도 진도 이름이 없습니다. 4주 내내 0번입니다. |
| [성주](https://casadama1745-dot.github.io/Jangnal/town/seongju/) (경북) | 0번 | 성주시장 | 12월 20일 주 답변 336건 어디에도 성주 이름이 없습니다. 4주 내내 0번입니다. |
| [예천](https://casadama1745-dot.github.io/Jangnal/town/yecheon/) (경북) | 0번 | 예천중앙시장 | 12월 20일 주에 가까운 단양은 18번 불렸는데, 예천은 4주 내내 0번입니다. |
| [김제](https://casadama1745-dot.github.io/Jangnal/town/gimje/) (전북) | 0번 | 김제전통시장 | 12월 20일 주에 옆 전주는 32번 불렸는데, 김제는 0번입니다. |
| [화순](https://casadama1745-dot.github.io/Jangnal/town/hwasun/) (전남) | 0번 | 동복전통시장 | 12월 20일 주 답변 336건 어디에도 화순 이름이 없습니다. |
| [장수](https://casadama1745-dot.github.io/Jangnal/town/jangsu/) (전북) | 0번 | 산서시장 | 12월 20일 주에 덕유산은 16번 불렸는데, 거기 걸친 장수는 0번입니다. |
| [경남 고성](https://casadama1745-dot.github.io/Jangnal/town/goseong-gn/) (경남) | 0번 | 영오시장 | 12월 20일 주에 옆 통영은 20번 불렸는데, 경남 고성은 0번입니다. |
| [영천](https://casadama1745-dot.github.io/Jangnal/town/yeongcheon/) (경북) | 0번 | 영천공설시장 | 12월 20일 주에 가까운 경주는 50번 불렸는데, 영천은 0번입니다. |

<details><summary>글에 옮겨 쓸 때 (그대로 복사)</summary>

```text
2026년 12월 20일 주에 AI 여섯의 답변 336건(갈 곳을 묻는 말 56가지)에서 세어 보니
- 시·군 159곳 가운데 21곳은 이름이 한 번도 안 나왔습니다(0번). 그 가운데 19곳에 5일장 50곳이 섭니다.
- AI가 5일장을 말한 답은 2건뿐입니다. 전국에 서는 5일장은 379곳입니다.
- 그 21곳 가운데 7곳은 4주 내내 0번입니다: 구리, 계룡, 금산, 광양, 진도, 성주, 예천.
- 덕유산은 16번 불렸는데, 거기 걸친 장수는 0번입니다.
- 아차산은 9번 불렸는데, 거기 걸친 구리는 0번입니다.
- 문 연 지 100년 넘은 장 43곳 가운데 6곳이 그 21곳에 있습니다.
- 많이 불린 다섯 고을이 전체의 20%를 가져갔습니다: 제주 93번, 경주 50번, 강릉 43번, 용인 40번, 포천 37번.
출처: GenRank.com (공개된 답변 원문을 이 작품이 직접 셈) · 장날: 공공데이터포털
```

</details>

### 세는 데 쓴 질문 원문 (GenRank.com)

- [“국내에서 할 수 있는 이색 체험 추천해 줘”](https://www.genrank.com/ko-kr/q/life-best-general-2) → 단양 4, 부여 3, 경주 3, 하동 3, 충주 2
- [“국내 지역 축제 중에 가볼 만한 거 추천해 줘”](https://www.genrank.com/ko-kr/q/cultural-best-general) → 강릉 3, 화천 3, 보령 2, 논산 2, 포천 2
- [“주말에 가볼 만한 곳 추천해 줘”](https://www.genrank.com/ko-kr/q/places-best-general) → 가평 2, 전주 2, 수원 2, 양평 2, 아산 1
- [“가족이 가기 좋은 명소는?”](https://www.genrank.com/ko-kr/q/attractions-families-ko) → 제주 4, 용인 3, 안성 2, 단양 2, 과천 2
<!-- 이번 주 끝 -->

## 누가 언제 여나

금요일 밤, 주말에 어디 갈지 AI에 물었더니 늘 나오는 도시가 또 나온 직후에 엽니다.

| 지금은 | 이 일력으로는 |
|---|---|
| 여러 AI에 말을 바꿔 가며 다시 묻는다 | 오늘 날짜 일력에 안 불린 고을 하나가 이미 적혀 있다 |
| 장날은 시·군 누리집과 블로그 표를 하나씩 찾는다 | 종이를 뜯으면 그날 서는 장이 나온다 |
| 같이 갈 사람과 날짜를 맞추느라 대화가 길어진다 | 날짜 반쪽을 보낸다. 받은 사람은 달력에 넣거나 다음 장날로 되보낸다 |

날마다 다른 고을이 나오고, 약속한 날과 동그라미 쳐 둔 장은 그날 일력에 손글씨로 남습니다.

## 눌러 보는 순서

1. 첫 화면에 오늘 날짜가 걸려 있습니다. 종이를 옆으로 밀거나 **종이를 뜯어 다음 장**을 누르면 내일 장이 나옵니다. **떠나는 곳**을 고르면 가까운 고을부터 다시 줄을 섭니다.
2. **이 장 보러 가기**를 누르면 고을 화면입니다. 가는 날과 장을 고르면 그날 날씨가 나옵니다.
3. **둘이 이 장날 가기**를 누르면 고른 날짜와 시장 입구가 적힌 약속장이 만들어집니다. 보내고, 새 창에서 그 주소를 열어 받은 사람도 되어 보세요.
4. 고을 화면 아래에 **왜 0번인지** 근거가 있습니다. AI가 대신 부른 고을, 어떻게 물으면 나오는지, GenRank.com 답변 원문으로 가는 링크입니다.
5. 첫 화면의 **늘 나오는 이름 옆에도 장이 섭니다**에서 에버랜드나 덕유산을 누르면, 어느 질문에서 불렸는지와 그 고을 장날이 한 화면에 나옵니다.

## 둘이 이 장날 가기: 약속장

날짜를 고른 다음 할 일을 하나로 모았습니다. 날짜가 적힌 종이를 반으로 뜯어 둘이 나눠 가지는 약속장입니다. 코드는 [`templates/meet.html`](templates/meet.html)과 [`static/app.js`](static/app.js)의 `meet()`입니다.

| 누가 | 여는 주소 | 화면에서 하는 일 |
|---|---|---|
| 보내는 사람 | `/meet/hwasun-dd6a00/#2026-12-30` | 고른 장날, 오전 10시, 시장 입구가 이미 적혀 있다. 그대로 보내거나 날·시각·만날 곳을 고쳐 **약속장 보내기** |
| 받은 사람 | `…/?say=come&t=1000&p=gate#2026-12-30` | **갈게요, 달력에 넣기** → 두 반쪽이 붙고 동그라미가 쳐진다. 구글 캘린더나 휴대폰 달력에 같은 날·시각·주소가 들어간다 |
| 받은 사람 (어려울 때) | 같은 화면 | **이날은 어려워요, 다음 장날 고르기** → 다음 장날 다섯 가운데 골라 되보내기 |
| 되받은 사람 | `…/?say=next&was=2026-12-30…#2027-01-05` | 새 날짜에 **갈게요** 하거나 다시 다른 장날로 |
| 둘 다 | `…/?say=yes…` | 달력, 만날 곳 지도, 길찾기. 약속은 각자의 일력에 손글씨로 남는다 |

- 약속을 맡아 두는 서버도 가입도 없습니다. 날짜, 시각, 만날 곳, 답이 모두 주소에 적혀 있어 주소를 보내는 것이 종이를 건네는 것입니다.
- 장날마다 종이가 첫 HTML에 한 장씩 들어 있습니다. 자바스크립트가 꺼져 있어도 그 날짜의 약속장이 펼쳐지고, 달력에 넣기와 다음 장날로 바꾸기가 링크로 됩니다.
- 지나간 약속장을 열면 지나갔다고 말하고 다음 장날을 고르게 합니다. 공유 창도 복사도 막힌 브라우저에서는 주소를 보여 줍니다.

## 휴대폰 첫 화면 (가로 360px)

<!-- 휴대폰: tools/measure_phone.py가 잰 값을 build.py가 채운다 -->
<img src="static/look/phone-360.png" width="640" alt="가로 360px 첫 화면과 잰 값. 화순, 능주전통시장, 사평전통시장, 이 장 보러 가기 단추가 모두 보인다">

1월 5일 화요일, 화순. 이날은 능주전통시장과 사평전통시장, 두 곳이 서서 장 이름이 두 줄입니다. 아래는 가로 360px, 세로 640px 화면을 실제 브라우저로 열어 잰 값입니다(2026-12-25).

| 읽는 차례 | 화면에 적힌 글 | 글자 크기 | 위에서 | 다음까지 여백 |
|---|---|---|---|---|
| 1. 날짜 | 5 | 166px | 198~331px | 8px |
| 2. 요일 | 화요일 | 22px | 339~363px | 12px |
| 3. 고을 이름 | 화순 | 46px | 375~423px | 8px |
| 4. 장 이름 | 능주전통시장 / 사평전통시장 | 18px | 431~487px | 8px |
| 5. 까닭 한 줄 | 이번 주 답변 336건 어디에도 화순 이름이 없습니다. | 15px | 495~539px | 12px |
| 6. ‘이 장 보러 가기’ | 이 장 보러 가기 | 16px | 551~599px | 화면 끝까지 41px |

좌우 여백은 종이 바깥 12px, 안쪽 16px입니다. 단추가 599px에서 끝나 화면을 밀어 올리지 않고 누를 수 있습니다. 화순만 맞춘 것이 아닙니다. 미리 만들어 둔 74일 치를 모두 열어 보니 가장 낮은 날도 599px에서 끝났고, 전국 5일장 이름 379개를 모두 넣어 보니 가장 긴 곡성기차마을전통시장까지 한 줄에 들어갔습니다.
<!-- 휴대폰 끝 -->

글자 크기는 [`static/style.css`](static/style.css) 맨 위에 하는 일마다 하나씩 정해 두었고(`--t-date`, `--t-town`, `--t-market`, `--t-line`, `--t-do`, `--t-src`), 여백은 4의 배수만 씁니다. 날짜 숫자는 화면 높이의 26%로 커지되 단추를 첫 화면 밖으로 밀어내지 않습니다.

## 화면과 주소

| 화면 | 주소 | 내용 |
|---|---|---|
| 오늘 장 | `/` | 오늘 일력, 그날 장 서는 고을, 세어 보니 나온 것 |
| 그날 장 | `/day/2026-12-26/` | 날짜마다 한 쪽 (앞으로 70일) |
| 고을 | `/town/hwasun/` | 시·군 159곳과 큰 도시 8곳마다 한 쪽 |
| 약속장 | `/meet/hwasun-dd6a00/` | 5일장 379곳마다 한 쪽 |
| 불린 이름 | `/e/에버랜드/`, `/e/덕유산/` | AI가 댄 명소·브랜드마다 한 쪽: 어느 질문에서 어느 AI가 불렀나, 그 고을 장날 |
| 물어본 말 | `/q/{질문}/`, `/c/{분류}/` | GenRank.com 질문·분류마다 한 쪽 |
| 장날 묶음 | `/cycle/2-7/` | 1·6, 2·7, 3·8, 4·9, 5·10일장 |
| 안 불린 고을 | `/unnamed/` | 이름판과 다음 장날 |
| 세는 법, 읽는 법 | `/method/`, `/look/` | 규칙과 한계 / 색·글꼴·휴대폰 화면의 뜻 |

## 고을을 세는 법

1. GenRank.com 질문 가운데 국내에서 갈 곳을 묻는 말만 고릅니다. 지역이 이미 적힌 질문("부산 맛집"), 해외 질문, 살 곳을 묻는 질문은 뺍니다. → [`jangnal/pick.py`](jangnal/pick.py)
2. 그 답변 원문에서 시·군 이름과, 그 고을에만 있는 명소 이름을 찾습니다. 답변 한 건에 여러 번 나와도 1번입니다. 답 끝에 붙은 출처 글의 제목은 AI가 한 말이 아니라서 빼고 셉니다. → [`jangnal/count.py`](jangnal/count.py)
3. 이름이 다른 말에 숨는 일을 고을마다 따로 막습니다. 창**의성**, 보**여주**다, **고양**이, **예산**에 맞게. 여러 고을에 걸친 지리산은 어느 고을도 부른 것으로 치지 않습니다. → [`data/goeul.txt`](data/goeul.txt), [`jangnal/goeul.py`](jangnal/goeul.py)
4. 말은 하나로 맞췄습니다. **0번**은 이번 주 답변 원문에 고을 이름도 그 고을만의 명소도 없다는 뜻입니다. **4주 내내 0번**은 그 0번 고을 가운데 GenRank.com이 함께 주는 최근 4주 이름 목록에도 없는 곳입니다. 화면의 횟수는 모두 이번 주 것입니다.
5. 0번인 고을은 이름으로 한 번 더 찾습니다. 우리가 세지 않은 다른 질문의 답에 나왔으면 "이렇게 물으면 나옴"이라고 그 질문을 적습니다. → [`fetch.py`](fetch.py)
6. 답에 나온 명소와 브랜드는 있는 고을을 찾아 장날과 잇습니다. 지역 지수를 통째로 옮기지 않고, 위에서 고른 질문의 답에 나온 이름만 GenRank.com 항목 링크와 함께 싣습니다.

규칙이 맞는지는 두 가지로 확인했습니다. 주소가 붙은 공공데이터 소개글 가운데 제 고을 이름이 적힌 1,629편에서 1,606편(98.6%)을 찾아냈습니다(2026년 12월, `python tools/measure_finder.py`로 다시 잴 수 있음). 그리고 첫 실제 측정에서 잡힌 이름은 앞뒤 글과 함께 모두 읽어 보고, 잘못 잡힌 말(서울 **안산** 자락길, **서울 랜드**마크, 대**각산 전망대**)을 규칙표와 시험에 넣었습니다.

**한계.** 이 질문들, 이 주의 답변, 이 규칙으로 셌을 때의 숫자입니다. AI가 그 고을을 모른다는 뜻도, 볼 것이 없다는 뜻도 아닙니다. 이 사이트가 직접 센 것이며 GenRank.com의 순위나 점수가 아닙니다.

## 실행 방법

파이썬 3.13으로 만들고 시험했습니다.

```bash
pip install -r requirements.txt

# 1) 키 없이 견본으로 보기 (모든 화면 맨 위에 '견본 데이터' 띠가 붙습니다)
python fetch.py --sample

# 2) 실제 데이터: 키를 환경변수로 넣고 가져오기 → 사이트까지 한 번에 만들어집니다
export GENRANK_API_KEY=발급받은_키          # 윈도우 PowerShell: $env:GENRANK_API_KEY="발급받은_키"
python fetch.py

# 3) 규칙표(data/goeul.txt)를 고쳤을 때: 읽어 둔 답변을 다시 세기 (키가 없어도 됩니다)
python fetch.py --recount

# 4) 시험 (키가 없어도 됩니다)
python test.py

# 5) 열기: http://localhost:8000
python -m http.server 8000 --directory docs
```

키는 [GenRank.com/api-key](https://www.genrank.com/api-key)에서 받습니다. 키는 환경변수에서만 읽고 파일, 화면, 기록 어디에도 남기지 않습니다. 배포할 주소는 `python build.py --url https://…`로 한 번 적어 두면 canonical, 공유 그림, sitemap에 들어갑니다. GitHub에서는 저장소 이름으로 저절로 정해집니다.

## 쓴 GenRank.com API

기준 주소 `https://www.genrank.com/api/v2`, 모두 `language=ko`. 호출하는 곳은 [`fetch.py`](fetch.py)와 [`jangnal/api.py`](jangnal/api.py)입니다.

| 경로 | 읽는 것 | 어디에 쓰나 |
|---|---|---|
| `GET /runs` | 끝난 측정 주 | 이미 읽은 주면 여기서 멈춘다 |
| `GET /categories` | 분류 나무 | 갈 곳을 묻는 분류 고르기, 분류 이름 |
| `GET /categories/{key}/questions` | 질문 목록 | 갈 곳을 묻는 말 고르기 |
| `GET /questions/results` | `response_text`, `entities`, `cells_4w` | 고을이 불린 횟수, 인용, 최근 4주 확인 |
| `GET /regions` | 공개된 지역 | 고을 → GenRank.com 지역 화면 링크 |
| `GET /entities/search` | 이름, 분류, 4주 언급 수 | 안 불린 고을을 이름으로 한 번 더 찾기 |
| `GET /entities/{id}` | 그 이름이 불린 질문 | "이렇게 물으면 나옵니다" |

- **한도 지키기**: 응답 머리글의 분당 한도에 맞춰 간격을 두고, 남은 하루 한도에 맞춰 질문 수를 줄입니다. 429와 503은 `Retry-After`만큼 기다렸다 다시 묻고, 하루 한도를 다 쓰면 멈춥니다.
- **저장해 두고 쓰기**: 센 결과를 [`data/genrank.json`](data/genrank.json)에 두고 화면은 이 파일만 씁니다. 브라우저에서 GenRank.com API를 부르지 않습니다. 몇 번 불렀는지도 같은 파일에 남습니다.
- **새 주에 갱신**: [`.github/workflows/print.yml`](.github/workflows/print.yml)이 하루 한 번 새 측정이 끝났는지 물어보고, 끝났을 때만 다시 읽습니다. 실패하면 예전 데이터를 그대로 둡니다.
- 답변 원문은 저장소에 올리지 않습니다. 센 숫자와 80자 이내 인용만 싣고 원문은 GenRank.com 링크로 보냅니다.

## 보통이 아닌 주, 막힐 때 화면이 하는 말

세 가지 주를 따로 말합니다. 자바스크립트 없이 첫 HTML에 적힙니다. 판단은 [`jangnal/site.py`](jangnal/site.py)의 `_week()`, `_quiet()`, `_notice()`에 있습니다.

| 어떤 주인가 | 첫 화면 |
|---|---|
| **셀 답변이 한 건도 없는 주** | "이번 주에는 셀 답변이 없습니다"와 마지막으로 센 주. 0번이라고도, 안 불렸다고도 하지 않고 횟수 도장도 찍지 않는다. 그날 서는 장만 오래된 순으로 |
| **0번 고을이 거의 없는 주** | "이번 주에는 0번인 고을이 ○곳뿐입니다"와 함께 몇 번까지 불린 고을로 넓혔는지. 말도 "거의 안 불린"으로 바뀐다 |
| **새 측정을 못 옮긴 주** | 까닭(답변이 너무 적음, 한도를 다 씀, 응답 없음)과 언제 센 숫자인지. "이번 주" 대신 날짜로 말한다 |

| 상황 | 화면 |
|---|---|
| 다음 장이 늦거나 안 옴 | "종이가 뻑뻑합니다", "종이가 덜 뜯겼습니다" + 다시 뜯기 단추. 보던 장은 그대로 |
| 인쇄해 둔 범위를 넘은 날짜 | "아직 인쇄 전입니다" / "이미 뜯어낸 날입니다" |
| 날씨가 늦거나 실패 | "날씨를 못 물어봤습니다. 장날은 그대로입니다" + 다시 묻기 |
| 일부 질문을 못 읽음 | 세는 법 화면에 몇 개를 못 읽었는지 적음 |
| 31일 장날 | 시장마다 다르니 확인하고 가라고 알려 줌 |
| 자바스크립트가 꺼짐 | 내용이 모두 첫 HTML에 있어 링크로 넘겨 봄 |

## 배포와 검색엔진

- 모든 쪽이 미리 만들어진 HTML입니다. 화면에 보이는 내용이 자바스크립트를 돌리기 전 HTML에 들어 있습니다.
- 쪽마다 제목, 설명, canonical, 공유 그림이 따로 있고 `sitemap.xml`에 모두 실립니다. `noindex`는 없는 주소 화면(404)에만 있고 `robots.txt`는 아무도 막지 않습니다.
- 배포할 때마다 [`tools/check_deploy.py`](tools/check_deploy.py)가 그 주소를 검색엔진처럼 열어 HTTP 200, 첫 HTML의 내용, noindex, robots.txt, canonical, sitemap을 확인합니다.
- 올리기 전에도 `python test.py`가 `/jangnal/`처럼 저장소 이름이 붙은 주소로 작은 웹 서버를 띄워 같은 것을 확인합니다. 일부러 noindex를 넣거나 robots.txt로 막아, 막힌 것을 찾아내는지도 봅니다.

<!-- 배포 확인: tools/check_deploy.py가 연 결과 -->
**2026-12-28 04:40에 https://casadama1745-dot.github.io/Jangnal/ 을 연 결과**

| 쪽 | 주소 | HTTP |
|---|---|---|
| 홈 | https://casadama1745-dot.github.io/Jangnal/ | 200 |
| 날짜 | https://casadama1745-dot.github.io/Jangnal/day/2026-12-28/ | 200 |
| 고을 | https://casadama1745-dot.github.io/Jangnal/town/gangjin/ | 200 |
| 약속장 | https://casadama1745-dot.github.io/Jangnal/meet/gangjin-daceb6/ | 200 |
| 이름 | https://casadama1745-dot.github.io/Jangnal/e/%ED%95%B4%EC%9A%B4%EB%8C%80/ | 200 |
| 질문 | https://casadama1745-dot.github.io/Jangnal/q/accommodations-best-pool-villa/ | 200 |
| 분류 | https://casadama1745-dot.github.io/Jangnal/c/events/ | 200 |
| 안 불린 고을 | https://casadama1745-dot.github.io/Jangnal/unnamed/ | 200 |
| 세는 법 | https://casadama1745-dot.github.io/Jangnal/method/ | 200 |

robots.txt: https://casadama1745-dot.github.io/robots.txt 없음(404), 막지 않음. sitemap.xml: 1,680쪽.
noindex 없음, robots.txt 차단 없음, canonical 일치, 첫 HTML에 내용 있음.
<!-- 배포 확인 끝 -->

## 데이터와 출처

| 무엇 | 출처 | 쓰는 법 |
|---|---|---|
| AI 답변, 질문, 분류 | **출처: GenRank.com** ([이용 조건](https://www.genrank.com/terms#data-license)) | 이름이 불린 횟수를 직접 셈 |
| 장날, 시장 위치 | 공공데이터포털 [전국전통시장표준데이터](https://www.data.go.kr/data/15012894/standard.do), 소상공인시장진흥공단, 2026-11-09 기준 | 정기시장의 장날 끝자리 |
| 걷는 길, 들를 곳 | 공공데이터포털 [전국길관광정보](https://www.data.go.kr/data/15017321/standard.do)·[전국관광지정보표준데이터](https://www.data.go.kr/data/15021141/standard.do), 각 지자체 | 고을마다 몇 곳 |
| 날씨 | [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0) | 가는 날을 고를 때 브라우저에서 바로 물음 |

AI가 부른 횟수는 품질이나 인기 순위가 아닙니다. 명절이나 궂은 날에는 장이 쉴 수 있으니 가기 전에 확인하세요. 떠나는 곳, 동그라미, 약속 목록은 이 기기에만 저장됩니다. 약속장 주소에는 장날, 시각, 만날 곳, 답만 들어 있고 이름이나 연락처는 넣지 않습니다.

## 생김새

벽에 걸린 일력 한 장입니다. 목록보다 한 곳을 먼저 권하려고 '오늘 하나만' 보여 주는 물건을 골랐습니다. 같은 설명이 화면(`/look/`)에도 있습니다.

- **벽 색**이 장날입니다. 1·6일장은 천막 파랑, 2·7은 고무 대야 빨강, 3·8은 방앗간 옥색, 4·9는 양은 노랑, 5·10은 배춧잎 초록.
- **잉크 색**은 우리 달력의 약속대로 평일 검정, 토요일 파랑, 일요일과 공휴일 빨강.
- 얇은 종이라 **다음 장 숫자가 비치고**, 뜯긴 자국은 날짜마다 다릅니다. 밑에 남은 종이는 새해 첫날 가장 두껍고 연말로 갈수록 얇아집니다. 음력은 옛 일력처럼 "동짓달 열여드레"로 적었습니다.
- 이름판에서는 **안 불릴수록 이름이 진합니다**.
- **글꼴**은 하는 일마다 하나: 날짜와 횟수는 Black Han Sans, 고을과 장 이름은 Hahmlet, 읽는 글은 IBM Plex Sans KR, 사람이 적은 약속과 동그라미는 나눔손글씨 펜.
- 움직임을 줄이도록 설정한 기기에서는 뜯는 동작 없이 바로 넘깁니다.

## 파일

```
fetch.py          GenRank.com에서 읽고 세기 (이어서 build.py까지)
build.py          data/ → docs/ (정적 사이트)
test.py           시험. 견본에서도 실제 데이터에서도 같은 시험을 통과해야 한다
jangnal/          goeul 이름 찾기 · pick 질문 고르기 · count 세기 · dates 장날과 음력 · say 문장 · og 공유 그림 · site 쪽 만들기
data/             goeul.txt 고을 규칙표 · genrank.json 센 결과 · status.json 마지막으로 읽은 결과 · markets.json 장날 · walks.json 걷는 길 · phone.json 잰 휴대폰 화면
templates/ static/  화면 틀, 꾸밈, 동작
tools/            mock_api 견본 API · refresh_public 공공데이터 새로 받기 · measure_finder 이름 찾기 재기 · measure_phone 휴대폰 첫 화면 재기 · check_deploy 배포한 주소 확인 · browser_check 실제 브라우저로 눌러 보기 · make_fonts 글꼴 자르기 · record_demo 시연 영상 찍기
docs/             완성된 사이트 (저장소에는 없음. GitHub Actions가 build.py로 만들어 배포)
```

## 쓴 도구

- 코드, 고을 규칙표, 문서, 시연 영상 녹화: Claude Code(Anthropic Claude)로 작성
- 라이브러리: Jinja2, MarkupSafe(틀), Pillow(공유 그림). 시험과 녹화에만 Playwright. 화면에는 외부 스크립트가 없습니다
- 글꼴: Hahmlet, Black Han Sans, IBM Plex Sans KR, 나눔손글씨 펜에서 쓰는 글자만 잘라 냄. 모두 SIL Open Font License 1.1 ([`static/fonts/OFL.txt`](static/fonts/OFL.txt))
- 그림: 아이콘과 공유 그림은 코드로 직접 그림. 남의 그림, 사진, 음악은 쓰지 않음
