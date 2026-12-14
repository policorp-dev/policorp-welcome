# Policorp Linux Welcome


![Policorp Welcome](data/img/policorp-welcome.png)


O **Policorp Linux Welcome** é uma aplicação de boas-vindas desenvolvida para orientar novos utilizadores no seu primeiro login no sistema Policorp Linux. A aplicação fornece acesso rápido a recursos úteis, configurações do sistema, manuais e ferramentas de recuperação.


## Funcionalidades
* **Detecção de Ambiente:** Ajusta automaticamente o conteúdo dependendo se o sistema está a correr em modo *Live* ou instalado.
* **Temas:** Suporte a temas Claro e Escuro, detectados automaticamente através das configurações do GNOME (`org.gnome.desktop.interface`).
* **Informações do Sistema:** Exibe detalhes sobre o hardware, distribuição e estado da bateria.
* **Ferramentas:** Links rápidos para configuração de utilizadores, backups e recuperação do sistema.


## Mantenedor
* **Edson Drosdeck** <edson.drosdeck@policorp.com.br>
* **Website:** [www.policorp.com.br](https://www.policorp.com.br)

## Instalação e Dependências
As dependências necessárias para a execução do projeto estão listadas no ficheiro de controlo Debian.


### Dependências de Execução
gir1.2-adw-1
gir1.2-gtk-4.0
lsb-release
pciutils
pkexec
passwd
procps
python3
python3-gi
sed
sudo
util-linux
whois


# Instalação para Desenvolvimento
- 1. Instalar dependências do sistema

```
sudo apt install gir1.2-adw-1 gir1.2-gtk-4.0 lsb-release pciutils pkexec passwd procps python3 python3-gi sed sudo util-linux whois
```

- 2. Clonar o repositório

```
git clone [https://github.com/policorp-dev/policorp-welcome.git](https://github.com/policorp-dev/policorp-welcome.git)
cd policorp-welcome
```

- 3. Executar a aplicação atual pelo inicializador

```
./policorp-linux-welcome
```

O aplicativo usa GNU gettext para traduzir a interface. O português é o texto original e o catálogo inglês fica em `po/en.po`; mensagens sem tradução continuam aparecendo em português. Para testar o inglês, defina `LANGUAGE=en` ou use `--language en`:

Exemplos de inicialização em inglês, incluindo a execução direta de `src/app.py`:

```
LANGUAGE=en ./policorp-linux-welcome
./policorp-linux-welcome --language en
python3 src/app.py --language en
```

O inicializador transmite automaticamente o locale ativo da sessão como `--language` quando a opção não é fornecida; um `--language` explícito prevalece. O argumento é tratado antes da inicialização do GTK, e tanto GTK quanto Python usam o mesmo domínio e catálogo gettext.

O perfil de apresentação é informado ao inicializador com `--oem vaio`, `--oem positivo` ou `--oem policorp` (também aceita letras maiúsculas). Se `--oem` não for fornecido, o inicializador usa `policorp`; a execução direta de `src/app.py` segue o mesmo padrão. Esse perfil escolhe a empresa no Sobre e os links. Em Informações do Sistema, VAIO e Positivo prevalecem quando informados; no perfil padrão `policorp`, a empresa é obtida de `/sys/class/dmi/id/sys_vendor`, como no legado: fabricantes reconhecidos são exibidos como `VAIO` ou `Positivo Tecnologia SA`, os demais mantêm o nome retornado pelo sistema e, se a leitura falhar ou estiver vazia, é exibido `Policorp Tecnologia`.

Após editar `po/en.po`, regenere o catálogo usado ao executar o checkout:

```
msgfmt --check --check-format -o locale/en/LC_MESSAGES/policorp-linux-welcome.mo po/en.po
```

A construção do pacote Debian compila e instala esse catálogo automaticamente.

# Criação do pacote

- 1. Instale as depências necessárias

```
sudo apt update
sudo apt install build-essential debhelper devscripts gettext
```

- 2. Crie o pacote .deb

```
debuild -uc -us
```

O pacote `.deb` será gerado no diretório pai do checkout.

# Licença
- Este projeto é software livre; pode redistribuí-lo e/ou modificá-lo sob os termos da GNU General Public License (GPL) versão 2 ou superior.
- Consulte o ficheiro debian/copyright incluído neste repositório para mais detalhes.