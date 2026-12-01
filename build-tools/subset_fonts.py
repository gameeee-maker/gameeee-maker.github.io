"""
重新產生自架中文字型子集。

GitHub Actions（.github/workflows/fonts.yml）會在 HTML 或 site.js 變動時自動執行，
平常不需要手動跑。若要手動執行：
  pip install fonttools brotli beautifulsoup4
  下載 Google Fonts 原檔 NotoSansTC[wght].ttf、NotoSerifTC[wght].ttf 放在 build-tools/
  python3 build-tools/subset_fonts.py   （在 repo 根目錄執行）

字型分工：
- Noto Sans TC（內文，400–700）：收錄全站所有頁面與 site.js 用到的字。
- Noto Serif TC（標題，700–900）：只收錄「使用襯線字的元素」裡的字，
  也就是 inline style 或 site.css 規則中指定 Noto Serif TC 的元素，
  加上 site.js 動態產生的襯線標題（SERIF_JS_TEXT、data-label、品牌資料的 label）。
  若 site.js 新增襯線標題文字，請一併加進 SERIF_JS_TEXT。
未收錄的字（例如訪客留言中的罕見字）會自動改用系統字型顯示。
"""
import glob
import json
import re

from bs4 import BeautifulSoup
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

BASE = set(chr(c) for c in range(0x20, 0x7f)) | set(chr(c) for c in range(0xff01, 0xff5f))
BASE |= set('，。、；：？！「」『』（）《》〈〉…—～・．％＋－＝／＆＠＃＄＊｜→←↑↓★☆')
SERIF_BASE = set(chr(c) for c in range(0x20, 0x7f)) | set('，。、；：？！「」『』（）《》〈〉…—～・．％＋－＝／＆＠＃＄＊｜→←↑↓★☆０１２３４５６７８９')
# site.js 以襯線字產生的固定文字（留言區標題、快速查看視窗標題）
SERIF_JS_TEXT = '訪客留言試玩重點遊戲選單優點限制'
SKIP = set('\n\r\t')


def html_files():
    return [f for f in glob.glob('**/*.html', recursive=True) if not f.startswith('build-tools')]


def serif_selectors():
    """從 site.css 找出指定 Noto Serif TC 的 CSS 選擇器。"""
    css = open('assets/css/site.css', encoding='utf-8').read()
    sels = []
    for sel, body in re.findall(r'([^{}@]+)\{([^{}]*)\}', css):
        if 'Noto Serif TC' in body:
            for s in sel.split(','):
                s = re.sub(r'::?[a-z-]+(\([^)]*\))?', '', s).strip()  # 去掉 :hover、::before 等
                if s:
                    sels.append(s)
    return sels


def collect():
    js = open('assets/js/site.js', encoding='utf-8').read()
    sans, serif = set(BASE) | set(js), SERIF_BASE | set(SERIF_JS_TEXT)
    sels = serif_selectors()
    for f in html_files():
        soup = BeautifulSoup(open(f, encoding='utf-8').read(), 'html.parser')
        for el in soup.find_all(attrs={'data-label': True}):
            serif |= set(el['data-label'])
        data = soup.find('script', id='brand-data')
        if data and data.string:
            for b in json.loads(data.string):
                serif |= set(str(b.get('label', '')))
        for t in soup(['script', 'style']):
            t.decompose()
        sans |= set(soup.get_text())
        for el in soup.find_all(style=re.compile('Noto Serif TC')):
            serif |= set(el.get_text())
        for s in sels:
            try:
                for el in soup.select(s):
                    serif |= set(el.get_text())
            except Exception:
                pass
    return ''.join(sorted(sans - SKIP)), ''.join(sorted(serif - SKIP))


def build(src, rng, out, text):
    f = TTFont(src)
    o = subset.Options()
    o.layout_features = ['kern', 'liga', 'palt', 'locl']
    o.name_IDs = ['*']
    o.notdef_outline = True
    s = subset.Subsetter(o)
    s.populate(text=text)
    s.subset(f)
    f = instancer.instantiateVariableFont(f, {'wght': rng})
    f.flavor = 'woff2'
    f.save(out)


if __name__ == '__main__':
    sans, serif = collect()
    build('build-tools/NotoSansTC[wght].ttf', (400, 700), 'assets/fonts/noto-sans-tc-sub.woff2', sans)
    build('build-tools/NotoSerifTC[wght].ttf', (700, 900), 'assets/fonts/noto-serif-tc-sub.woff2', serif)
    print('done: sans', len(sans), 'chars, serif', len(serif), 'chars')
