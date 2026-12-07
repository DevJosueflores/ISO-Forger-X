# ISO Forger X

> **PT-BR** | [English](#english) | [Limites honestos](docs/limits.md) | [Arquitetura](docs/architecture.md)

## Português

### O que é

O **ISO Forger X** é um aplicativo de desktop para **inspecionar, personalizar e reconstruir ISOs de instalação do Windows**: abrir uma ISO, ver o que tem dentro dela, marcar programas e componentes para remover, aplicar um preset (Mínimo, Gamer, Privacidade), reconstruir uma ISO inicializável e conferir o resultado — primeiro numa **prévia simulada** e, se quiser, num **test-boot real com QEMU e RAM ajustável (1 a 8 GB)**.

### O que NÃO é

**Não é uma máquina virtual mágica que roda Windows sem gastar recursos.** Isso não existe: um Windows de verdade rodando dentro de qualquer programa **sempre** usa CPU e RAM do computador — não há como fugir disso. O ISO Forger X é honesto sobre isso:

- **Inspecionar e editar a ISO** é só manipulação de arquivos — quase nenhum recurso.
- **A prévia é uma SIMULAÇÃO** — uma área de trabalho de mentira, claramente rotulada, que mostra como o sistema *ficaria*. Nenhum Windows real executa ali.
- **O test-boot com QEMU é real — e por isso custa recursos**, com RAM **ajustável de 1 a 8 GB (padrão 2 GB)** — quanto mais RAM você escolher, mais RAM do seu PC é usada durante o teste.

Leia [docs/limits.md](docs/limits.md) antes de usar. É a verdade nua e crua, sem marketing.

### Prévia do design

![Prévia do ISO Forger X](assets/preview.png)

À esquerda, o assistente de instalação (Inno Setup); à direita, a janela principal real do programa — abas Início / Analisar / Editar / Atualizar / Executar / Configurações, zona de arrastar a ISO, painel "Informações da ISO" e os 6 cartões de ação.

### Como usar

1. **Abrir ISO** — selecione um arquivo `.iso` do Windows. O ISO Forger X lista o conteúdo e detecta a edição.
2. **Marcar para remover** — na lista de programas/componentes, marque o que você quer tirar (ex.: aplicativos AppX pré-instalados).
3. **Aplicar um preset** — escolha `Mínimo`, `Gamer` ou `Privacidade`, ou combine o preset com suas marcações manuais.
4. **Reconstruir** — o ISO Forger X extrai a ISO, remove os itens do `install.wim` (via DISM no Windows ou wimlib no Linux) e gera uma ISO inicializável nova (via `oscdimg` ou `xorriso`).
5. **Execução simulada** — veja a área de trabalho simulada do sistema modificado, com os apps removidos ausentes da lista.
6. **Test-boot opcional (QEMU)** — se quiser provar que a ISO inicializa de verdade, rode o test-boot escolhendo a RAM do teste (1 / 2 / 4 / 8 GB, padrão 2 GB).

### Requisitos

- Python 3.10+
- **Windows:** DISM (já vem no Windows) + `oscdimg` (Windows ADK) para reconstrução completa.
- **Linux:** `wimlib-imagex` + `xorriso`; QEMU opcional para o test-boot.
- O projeto **não inclui nenhum arquivo do Windows** — você usa a sua própria ISO licenciada.

### Estrutura do projeto

```
iso-forger-x/
├── README.md
├── LICENSE
├── .gitignore
├── assets/
│   └── preview.png    # prévia do design (assistente + janela principal)
├── installer-app/     # instalador Windows (Inno Setup 6, sem anúncios)
│   ├── ISOForgerX.iss # script do instalador
│   ├── README.md      # como gerar o .exe e o instalador
│   ├── icon.ico       # ícone do programa/instalador
│   ├── wizard-image.bmp
│   └── wizard-small-image.bmp
├── docs/
│   ├── limits.md          # limites honestos (leia primeiro)
│   ├── architecture.md    # como o aplicativo funciona
│   └── presentation.html  # apresentação com demonstração animada
├── src/
│   └── iso_forger_x/  # pacote Python (só stdlib, GUI tkinter)
│       ├── __init__.py
│       ├── __main__.py    # ponto de entrada: python -m iso_forger_x
│       ├── app.py         # GUI (tema Orion) + janela de execução simulada
│       ├── iso_reader.py  # leitor ISO9660 em Python puro
│       ├── presets.py     # dicionário PRESETS + correspondência
│       └── rebuild.py     # plano/execução da reconstrução + QEMU (limitado)
└── tests/
    └── test_iso_reader.py
```

### Licença

MIT — veja [LICENSE](LICENSE).

---

<a id="english"></a>
## English

### What it is

**ISO Forger X** is a desktop application to **inspect, customize and rebuild Windows installation ISOs**: open an ISO, see what's inside it, check programs and components to remove, apply a preset (Minimal, Gaming, Privacy), rebuild a bootable ISO, and check the result — first in a **simulated preview**, and optionally in a **real QEMU test-boot with adjustable RAM (1 to 8 GB)**.

### What it is NOT

**It is not a magic virtual machine that runs Windows for free.** That does not exist: a real Windows running inside any program **always** uses the host's CPU and RAM — there is no way around it. ISO Forger X is honest about that:

- **Inspecting and editing the ISO** is just file manipulation — almost no resources.
- **The preview is a SIMULATION** — a mock desktop, clearly labelled, showing what the system *would* look like. No real Windows runs there.
- **The QEMU test-boot is real — and therefore costs resources**, with RAM **adjustable from 1 to 8 GB (default 2 GB)** — the more RAM you pick, the more host RAM is used during the test.

Read [docs/limits.md](docs/limits.md) before using it. It is the plain truth, no marketing.

### How to use

1. **Open ISO** — pick a Windows `.iso` file. ISO Forger X lists its contents and detects the edition.
2. **Check items to remove** — in the programs/components list, check what you want gone (e.g. pre-installed AppX apps).
3. **Apply a preset** — choose `Minimal`, `Gaming` or `Privacy`, or combine a preset with your manual checks.
4. **Rebuild** — ISO Forger X extracts the ISO, removes items from `install.wim` (via DISM on Windows or wimlib on Linux) and produces a new bootable ISO (via `oscdimg` or `xorriso`).
5. **Simulated run** — see the simulated desktop of the modified system, with removed apps absent from the list.
6. **Optional QEMU test-boot** — if you want proof the ISO actually boots, run the test-boot with the RAM you pick (1 / 2 / 4 / 8 GB, default 2 GB).

### Requirements

- Python 3.10+
- **Windows:** DISM (built in) + `oscdimg` (Windows ADK) for full rebuilds.
- **Linux:** `wimlib-imagex` + `xorriso`; QEMU optional for test-boot.
- This project **ships no Windows files** — you use your own licensed ISO.

### Project tree

Same layout as above (`src/` = application code, `presets/` = declarative JSON presets, `docs/` = documentation, `tests/` = test suite).

### License

MIT — see [LICENSE](LICENSE).
