"""GenRank.com의 질문 가운데 '국내에서 갈 곳을 묻는 말'만 고른다.

빼는 질문
  - 지역이 이미 적힌 질문: "부산 맛집"에 영양이 안 나오는 건 당연하다.
  - 해외를 묻는 질문: "여행하기 가장 좋은 나라는 어디인가?"
  - 갈 곳이 아니라 물건·회사·살 곳을 묻는 질문: "여행용 캐리어 추천", "가장 살기 좋은 도시는?"
"""

from __future__ import annotations

import re

from .goeul import Finder, clean

# 먼저 볼 분류. 이름은 GenRank.com 화면에 보이는 그대로.
ROOTS = ["장소 및 위치", "이벤트 및 경험", "활동 및 실천", "서비스"]

# 갈 곳을 묻는 말이 분명한 것
TRIP = re.compile(
    r"여행|관광지|가\s?볼\s?만|갈\s?만한|나들이|드라이브|당일치기|휴가지|피서지|캠핑장|글램핑|온천|해수욕장|축제|휴양림|"
    r"벚꽃|단풍|꽃구경|눈꽃|일출|일몰|해돋이|해넘이|템플스테이|둘레길|트레킹|등산\s?코스|명산|명소|차박|"
    r"테마파크|놀이공원|놀이동산|워터파크|동물원|아쿠아리움|크리스마스\s?마켓|야시장|레일바이크|케이블카|짚라인|루지|"
    r"수상\s?레저|래프팅|패러글라이딩|이색\s?체험|체험\s?마을"
)
# '장소 및 위치' 분류 안에서는 이런 말도 갈 곳을 묻는 말로 본다
PLACE = re.compile(
    r"어디|바닷가|바다|해변|섬|등산|산행|산책|야경|시장|한옥|사찰|계곡|폭포|호수|저수지|동굴|정원|수목원|식물원|공원|스키장|썰매|"
    r"데이트|소풍|마을|유산|유적|고택|서원|박물관|미술관|전망대|핫플|파크|목장|농장|체험|골프장|낚시터|천문대|펜션|숙소|"
    r"산(?:은|이|을)?\s*(?:추천|알려|베스트|순위)"
)
STRONG = re.compile(r"국내|우리나라|전국|여행지|가\s?볼\s?만|나들이|드라이브|당일치기|관광지|명소|축제|주말|겨울|봄|여름|가을")
ABROAD = re.compile(
    r"해외|외국|세계(?!\s?(?:자연|문화|기록)?유산)|글로벌|지구|(?<!우리)나라|신혼여행|유럽|아시아|아프리카|미국|미주|캐나다|하와이|괌|사이판|일본|도쿄|오사카|후쿠오카|교토|홋카이도|삿포로|오키나와|"
    r"중국|상하이|베이징|홍콩|마카오|대만|타이베이|베트남|다낭|나트랑|하노이|태국|방콕|푸켓|치앙마이|필리핀|세부|보라카이|발리|인도네시아|"
    r"싱가포르|말레이시아|인도|몽골|호주|시드니|뉴질랜드|영국|런던|프랑스|파리|이탈리아|로마|스페인|바르셀로나|독일|스위스|체코|프라하|"
    r"오스트리아|그리스|산토리니|터키|튀르키예|이집트|두바이|멕시코|브라질|페루|옐로스톤|알프스|에베레스트|직항|환율|비자"
)
THING = re.compile(
    r"여행사|보험|카드|적금|항공|렌터카|렌트카|캐리어|여행용|예약|플랫폼|어플|앱\b|앱\s|사이트|유튜브|유튜버|작가|예능|브랜드|체인|회원권|"
    r"용품|장비|텐트|의자|등산화|등산복|스틱|가방|낚싯대|코인|게임|시상식|콘퍼런스|컨퍼런스|박람회|세미나|웨딩홀|독서실|스터디|기숙사|"
    r"오피스|요양|장례|추모|봉안|병원|소아과|진료|학원|대학|살기|백화점|펫시팅|업체|스크린|체험단|매트|침낭"
)
AREA = re.compile(
    r"수도권|강원|충청|전라|경상|호남|영남|영동|영서|경기|경남|경북|전남|전북|충남|충북|제주|서울|한강|동해|서해|남해|지리산|설악산|한라산"
)
ASK_AT = r"(?:에서|에)?\s*(?:여행|가\s?볼|맛집|명소|축제|카페|숙소|관광|펜션|드라이브|데이트)"


def safe(slug) -> bool:
    """주소와 파일 이름으로 그대로 써도 되는 주소말인가."""
    return isinstance(slug, str) and re.fullmatch(r"[\w.\-]{1,110}", slug) is not None and len(slug.encode()) < 200 and not slug.endswith(".")


def is_trip_category(key) -> bool:
    """장소·행사·활동 분류인가. '곡성'은 영화 분류에, '강진'은 트로트 분류에도 있어서 가려야 한다."""
    return isinstance(key, str) and re.match(r"(?:places|events|activities)(?:-|$)", key) is not None and not re.search(r"realestate|health|education|wedding", key)


def roots(categories: list[dict]) -> list[dict]:
    """맨 위 분류를 볼 순서대로. 이름이 바뀌어 하나도 안 맞으면 맨 위 분류를 모두 본다."""
    top = [c for c in categories if not c.get("parent_key")]
    named = [c for name in ROOTS for c in top if (c.get("name_ko") or "").strip() == name]
    return named or top


def is_place(root: dict) -> bool:
    return (root.get("name_ko") or "").strip() == ROOTS[0]


class Picker:
    def __init__(self, finder: Finder):
        self.finder = finder

    def pinned(self, text: str) -> bool:
        """질문이 이미 지역을 못 박았나."""
        if AREA.search(text):
            return True
        for tid, hit in self.finder.find(text)[0].items():
            if hit.called or (hit.maybe and re.search(self.finder.towns[tid].name + ASK_AT, text)):
                return True
        return False

    def score(self, question: dict, place: bool) -> float | None:
        """클수록 먼저 읽는다. None이면 읽지 않는다."""
        text = clean(question.get("text") or "")
        if not text or question.get("status") == "retired" or question.get("region_id"):
            return None
        if not (TRIP.search(text) or (place and PLACE.search(text))):
            return None
        if ABROAD.search(text) or THING.search(text) or self.pinned(text):
            return None
        points = 2.0 * len(set(STRONG.findall(text))) + (3 if place else 0) + (2 if TRIP.search(text) else 0)
        try:
            popular = float((question.get("rank") or {}).get("score") or 0) / 100
        except (TypeError, ValueError):
            popular = 0
        return points + min(1.0, max(0.0, popular))

    def choose(self, listed: list[tuple[dict, str, bool]], budget: int) -> list[tuple[dict, str]]:
        """(질문, 분류 key, 장소 분류인가) 목록에서 budget개. 점수가 같으면 주소말 순서라 늘 같은 결과가 나온다."""
        scored, seen = [], set()
        for question, category, place in listed:
            slug = question.get("slug")
            if not safe(slug) or slug in seen:
                continue
            points = self.score(question, place)
            if points is not None:
                seen.add(slug)
                scored.append((-points, slug, question, category))
        scored.sort(key=lambda x: x[:2])
        return [(q, c) for _, _, q, c in scored[:budget]]
