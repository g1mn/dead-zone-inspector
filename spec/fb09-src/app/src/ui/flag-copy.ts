// FB09 배너용 플래그 주소 복사 버튼. chrome:// 주소는 웹 페이지에서 링크로 열 수 없어 복사로 준다.
import type { Translate } from '../bench/page';

export const PROMPT_API_FLAG = 'chrome://flags/#prompt-api-for-gemini-nano-multimodal-input';

export function flagCopyButton(doc: Document, t: Translate): HTMLButtonElement {
  const b = doc.createElement('button');
  b.type = 'button';
  b.className = 'flag-copy';
  b.textContent = t('banner.copyFlag');
  b.title = PROMPT_API_FLAG;
  b.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(PROMPT_API_FLAG);
      b.textContent = t('banner.flagCopied');
    } catch {
      // 클립보드가 막히면 주소를 그대로 보여 준다
      b.textContent = PROMPT_API_FLAG;
    }
  });
  return b;
}
