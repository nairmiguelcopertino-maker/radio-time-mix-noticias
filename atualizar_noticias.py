#!/usr/bin/env python3
"""Copia a lista pública de notícias do site existente, sem alterar o site de origem."""
import json, os, sys, tempfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import urlparse

SOURCE = 'https://site.zapia.com/2kmzem9x'
OUTPUT = os.path.join(os.path.dirname(__file__), 'noticias.json')

class Noticias(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.section = False
        self.section_depth = 0
        self.item = None
        self.depth = 0
        self.in_link = False
        self.in_time = False
        self.in_body = False
        self.items = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'section':
            if self.section:
                self.section_depth += 1
            elif attrs.get('id') == 'noticias':
                self.section, self.section_depth = True, 1
        if not self.section:
            return
        if tag == 'div' and 'news' in attrs.get('class', '').split():
            if self.item is not None:
                self.save_item()
            self.item = {'titulo':'', 'endereco':'', 'data':'', 'resumo':''}
            self.depth = 1
            self.in_link = self.in_time = self.in_body = False
            return
        if self.item is not None:
            if tag == 'div': self.depth += 1
            if tag == 'a' and not self.item['endereco']:
                self.item['endereco'] = attrs.get('href', '')
                self.in_link = True
            if tag == 'span' and 'time' in attrs.get('class', '').split(): self.in_time = True
            if tag == 'br': self.in_body = True
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in ('br','img','meta','link','input','hr'): self.handle_endtag(tag)
    def save_item(self):
        item = {k:' '.join(v.split()) for k,v in self.item.items()}
        if item['titulo'] and urlparse(item['endereco']).scheme in ('https', 'http'):
            self.items.append(item)
        self.item = None
    def handle_endtag(self, tag):
        if not self.section: return
        if self.item is not None:
            if tag == 'a': self.in_link = False
            if tag == 'span': self.in_time = False
            if tag == 'div':
                self.depth -= 1
                if self.depth == 0:
                    self.save_item()
        if tag == 'section':
            self.section_depth -= 1
            if not self.section_depth: self.section = False
    def handle_data(self, data):
        if self.item is None: return
        if self.in_link: self.item['titulo'] += data
        elif self.in_time: self.item['data'] += data
        elif self.in_body: self.item['resumo'] += data

def main():
    req = Request(SOURCE, headers={'User-Agent':'Mozilla/5.0 (compatible; RadioTimeMixNoticias/1.0)'})
    with urlopen(req, timeout=40) as response:
        if response.status != 200: raise RuntimeError('A origem não respondeu normalmente')
        raw = response.read(8_000_001)
    if len(raw) > 8_000_000: raise RuntimeError('Página excede o limite seguro')
    parser = Noticias(); parser.feed(raw.decode('utf-8')); parser.close()
    if not parser.items: raise RuntimeError('Nenhuma notícia encontrada; mantendo a cópia anterior')
    data = {'consultado_em': datetime.now(timezone.utc).isoformat(), 'origem':SOURCE, 'noticias': parser.items}
    directory = os.path.dirname(OUTPUT)
    fd, temporary = tempfile.mkstemp(prefix='.noticias-', dir=directory)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, separators=(',',':'))
        os.replace(temporary, OUTPUT)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)
    print(f"{len(parser.items)} notícias obtidas de {SOURCE}")

if __name__ == '__main__':
    try: main()
    except Exception as e:
        print('Falha ao atualizar notícias:', str(e), file=sys.stderr)
        sys.exit(1)
