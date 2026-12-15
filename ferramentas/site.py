#!/usr/bin/env python3
"""Site do Painel Dominion: só visualização, com os dados cifrados.

Como funciona
- Cada arquivo de dados vira dados/<id>.bin: JSON compactado (gzip) e cifrado com AES-256-GCM.
  A chave AES de cada arquivo é cifrada com a chave pública RSA-3072 (OAEP, SHA-256) que está em chave_publica.pem.
- A chave privada fica em chave.json, cifrada com a senha (PBKDF2-SHA256, 600.000 iterações, AES-256-GCM).
  Só quem sabe a senha abre os dados; para atualizar o site basta a chave pública (nenhum segredo fica aqui).

Comandos
  python3 ferramentas/site.py dado <id> <arquivo.json> [fonte]   cifra um conjunto de dados (usa "rows" se existir);
                                                                fonte = source.url do datasets/<id> no painel
  python3 ferramentas/site.py docs <arquivo.json> [fonte]        cifra as marcações do painel (trocas, abordagem, IRPF);
                                                                fonte = updatedAt mais recente das marcações
  python3 ferramentas/site.py codigo <pasta_do_painel>      cifra a página e os scripts do painel
  python3 ferramentas/site.py conferir                      lista o que está publicado (sem abrir os dados)
Uso único (já feito): chaves, abrir.
"""
import base64, gzip, json, os, sys, hashlib, getpass
from datetime import datetime, timezone
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, 'dados')
ITER = 600000
b64 = lambda b: base64.b64encode(b).decode()
ub64 = lambda s: base64.b64decode(s)
agora = lambda: datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def publica():
    with open(os.path.join(RAIZ, 'chave_publica.pem'), 'rb') as f:
        return serialization.load_pem_public_key(f.read())


def cifrar(obj, pub=None):
    """obj (JSON) -> envelope {v, k, iv, ct} em base64."""
    pub = pub or publica()
    bruto = gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), mtime=0)
    k = AESGCM.generate_key(bit_length=256); iv = os.urandom(12)
    ct = AESGCM(k).encrypt(iv, bruto, None)
    ek = pub.encrypt(k, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    return {'v': 1, 'k': b64(ek), 'iv': b64(iv), 'ct': b64(ct)}


def gravar(nome, env):
    os.makedirs(DADOS, exist_ok=True)
    with open(os.path.join(DADOS, nome + '.bin'), 'w') as f:
        json.dump(env, f, separators=(',', ':'))


def indice(nome, origem, fonte=None):
    p = os.path.join(DADOS, 'indice.json')
    ind = json.load(open(p)) if os.path.exists(p) else {'arquivos': {}}
    ind['arquivos'][nome] = {'atualizado': agora(), 'origem': origem}
    if fonte: ind['arquivos'][nome]['fonte'] = fonte
    ind['gerado_em'] = agora()
    with open(p, 'w') as f:
        json.dump(ind, f, ensure_ascii=False, indent=1, sort_keys=True)


def cmd_dado(ident, arq, fonte=None):
    d = json.load(open(arq, encoding='utf-8'))
    linhas = d['rows'] if isinstance(d, dict) and 'rows' in d else d
    if not isinstance(linhas, list):
        sys.exit('o arquivo não tem uma lista de linhas')
    gravar('ds-' + ident, cifrar({'id': ident, 'rows': linhas, 'gerado_em': agora()}))
    indice('ds-' + ident, os.path.basename(arq), fonte)
    print('ok', ident, len(linhas), 'linhas')


def cmd_docs(arq, fonte=None):
    d = json.load(open(arq, encoding='utf-8'))
    if 'trocas_marcadas' not in d or 'docs' not in d:
        sys.exit('esperado {"trocas_marcadas": [...], "docs": {...}}')
    gravar('docs', cifrar(dict(d, gerado_em=agora())))
    indice('docs', os.path.basename(arq), fonte)
    print('ok docs', len(d['trocas_marcadas']), 'marcações,', len(d['docs']), 'documentos')


def cmd_codigo(pasta):
    ler = lambda n: open(os.path.join(pasta, n), encoding='utf-8').read()
    html = ler('index.html')
    corpo = html[html.index('<div class="hc" id="painel">'):html.index('<script src="fmt.js">')]
    extra = os.path.join(RAIZ, 'ferramentas')
    pacote = {
        'corpo': corpo,
        'css': ler('styles.css') + '\n' + open(os.path.join(extra, 'leitura.css'), encoding='utf-8').read(),
        'scripts': [ler('fmt.js'), open(os.path.join(extra, 'leitura.js'), encoding='utf-8').read(), ler('app.js')]
                   + ([ler('meta2.js')] if os.path.exists(os.path.join(pasta, 'meta2.js')) else [])   # Meta e objetivo: layout de 15/12/2026
                   + [ler('fundos.js'), ler('irpf.js')],
        'gerado_em': agora(),
    }
    gravar('codigo', cifrar(pacote))
    indice('codigo', 'painel')
    print('ok código', sum(len(s) for s in pacote['scripts']), 'caracteres de script')


def cmd_conferir():
    ind = json.load(open(os.path.join(DADOS, 'indice.json')))
    for k, v in sorted(ind['arquivos'].items()):
        tam = os.path.getsize(os.path.join(DADOS, k + '.bin'))
        print(f"{k:22s} {v['atualizado']}  {tam:>8d} bytes  ({v['origem']})  fonte {v.get('fonte', '-')}")


# ---------- uso único / conferência local (pedem a senha; nada é salvo) ----------
def kdf(senha, sal):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=sal, iterations=ITER).derive(senha.encode('utf-8'))


def cmd_chaves():
    senha = os.environ.get('SENHA_SITE') or getpass.getpass('Senha nova: ')
    priv = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    der = priv.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    sal = os.urandom(16); iv = os.urandom(12)
    ct = AESGCM(kdf(senha, sal)).encrypt(iv, der, None)
    with open(os.path.join(RAIZ, 'chave.json'), 'w') as f:
        json.dump({'v': 1, 'kdf': 'PBKDF2-SHA256', 'iter': ITER, 'sal': b64(sal), 'iv': b64(iv), 'ct': b64(ct)}, f, indent=1)
    with open(os.path.join(RAIZ, 'chave_publica.pem'), 'wb') as f:
        f.write(priv.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    print('chaves criadas')


def privada(senha):
    c = json.load(open(os.path.join(RAIZ, 'chave.json')))
    der = AESGCM(kdf(senha, ub64(c['sal']))).decrypt(ub64(c['iv']), ub64(c['ct']), None)
    return serialization.load_der_private_key(der, password=None)


def abrir(priv, nome):
    env = json.load(open(os.path.join(DADOS, nome + '.bin')))
    k = priv.decrypt(ub64(env['k']), padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    return json.loads(gzip.decompress(AESGCM(k).decrypt(ub64(env['iv']), ub64(env['ct']), None)))


def cmd_abrir():
    priv = privada(os.environ.get('SENHA_SITE') or getpass.getpass('Senha: '))
    ind = json.load(open(os.path.join(DADOS, 'indice.json')))
    for k in sorted(ind['arquivos']):
        o = abrir(priv, k)
        print(k, 'ok', len(o.get('rows', o.get('trocas_marcadas', o.get('scripts', [])))))


if __name__ == '__main__':
    a = sys.argv[1:]
    cmds = {'dado': (cmd_dado, 2, 3), 'docs': (cmd_docs, 1, 2), 'codigo': (cmd_codigo, 1, 1), 'conferir': (cmd_conferir, 0, 0), 'chaves': (cmd_chaves, 0, 0), 'abrir': (cmd_abrir, 0, 0)}
    if not a or a[0] not in cmds or not (cmds[a[0]][1] <= len(a) - 1 <= cmds[a[0]][2]):
        sys.exit(__doc__)
    cmds[a[0]][0](*a[1:])
