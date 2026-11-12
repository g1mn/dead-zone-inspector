// 점검 항목 8종(spec/agy-pwa.md 1.2·2.4). 위험도는 field/risk-map.json 기본값과 같다.
import { ITEM_CODES, type ItemCode, type Risk } from '../inference/types';

export { ITEM_CODES };

export const RISK_IF_PROBLEM: Record<ItemCode, Risk> = {
  water_leak: 'low',
  crack: 'medium',
  passage: 'high',
  fire_door: 'high',
  extinguisher_access: 'high',
  exit_sign: 'high',
  drain: 'medium',
  extinguisher_gauge: 'high',
};

export interface SourceRef { label: string; url: string }

const KR_DEFECT = 'https://www.law.go.kr/행정규칙/공동주택하자의조사,보수비용산정및하자판정기준';
const KR_FIRE = 'https://www.law.go.kr/법령/소방시설설치및관리에관한법률';
const KR_EVAC = 'https://www.law.go.kr/법령/건축물의피난ㆍ방화구조등의기준에관한규칙';
const KR_NFTC101 = 'https://www.law.go.kr/행정규칙/소화기구및자동소화장치의화재안전기술기준%28NFTC101%29';
const KR_NFTC303 = 'https://www.law.go.kr/행정규칙/유도등및유도표지의화재안전기술기준%28NFTC303%29';
const KR_SELF = 'https://www.law.go.kr/행정규칙/소방시설자체점검사항등에관한고시';
const US_1910_22 = 'https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-D/section-1910.22';
const US_1910_37 = 'https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-E/section-1910.37';
const US_1910_157 = 'https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-L/section-1910.157';

// 출처 줄은 원문 그대로(번역하지 않는다)
export const SOURCES: Record<ItemCode, { kr: SourceRef; intl: SourceRef }> = {
  water_leak: {
    kr: { label: '공동주택 하자의 조사, 보수비용 산정 및 하자판정기준 제48조', url: KR_DEFECT },
    intl: { label: '29 CFR 1910.22(a)(3)', url: US_1910_22 },
  },
  crack: {
    kr: { label: '공동주택 하자의 조사, 보수비용 산정 및 하자판정기준 제7조', url: KR_DEFECT },
    intl: { label: '29 CFR 1910.22(d)(3)', url: US_1910_22 },
  },
  passage: {
    kr: { label: '소방시설 설치 및 관리에 관한 법률 제16조①', url: KR_FIRE },
    intl: { label: '29 CFR 1910.37(a)(3)', url: US_1910_37 },
  },
  fire_door: {
    kr: { label: '건축물의 피난·방화구조 등의 기준에 관한 규칙 제14조②', url: KR_EVAC },
    intl: { label: '29 CFR 1910.37(a)(4)', url: US_1910_37 },
  },
  extinguisher_access: {
    kr: { label: 'NFTC 101 2.1.1.6', url: KR_NFTC101 },
    intl: { label: '29 CFR 1910.157(c)(1)', url: US_1910_157 },
  },
  exit_sign: {
    kr: { label: 'NFTC 303 2.3.1.5', url: KR_NFTC303 },
    intl: { label: '29 CFR 1910.37(b)(4)', url: US_1910_37 },
  },
  drain: {
    kr: { label: '공동주택 하자판정기준 제20조①', url: KR_DEFECT },
    intl: { label: '29 CFR 1910.22(a)(2)', url: US_1910_22 },
  },
  extinguisher_gauge: {
    kr: { label: '소방시설 자체점검사항 등에 관한 고시 별지 제6호', url: KR_SELF },
    intl: { label: '29 CFR 1910.157(c)(4)', url: US_1910_157 },
  },
};
