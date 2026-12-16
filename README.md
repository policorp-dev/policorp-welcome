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

O aplicativo usa GNU gettext para traduzir a interface. O português é o texto original e o catálogo inglês fica em `po/en.po`; mensagens sem tradução continuam aparecendo em português. Quando uma lista de idiomas contém português, o aplicativo insere `C` depois da primeira preferência portuguesa para que a ausência de catálogo em português não faça o gettext selecionar uma preferência inglesa posterior. Como no Python legado, o inicializador consulta somente `LANG`: se o valor antes do primeiro ponto for exatamente `pt_BR`, passa `--language pt_BR`; em qualquer outro caso, passa `--language en`. Assim, `LANGUAGE`, `LC_ALL` e `LC_MESSAGES` não alteram essa escolha padrão. Para testar o inglês, use `--language en`:

Exemplos de inicialização em inglês, incluindo a execução direta de `src/app.py`:

```
./policorp-linux-welcome --language en
python3 src/app.py --language en
```

O inicializador transmite automaticamente a escolha derivada de `LANG` como `--language`; um `--language` explícito prevalece. A preferência portuguesa é normalizada em `src/app.py` antes da inicialização do GTK. Na execução direta de `src/app.py`, sem `--language`, a seleção continua a cargo das preferências gettext do ambiente. Tanto GTK quanto Python usam o mesmo domínio e catálogo gettext.

Os arquivos `.desktop` chamam o inicializador instalado em `/usr/share/policorp-linux-welcome/`, não os arquivos do checkout. Para distribuir uma correção de idioma, gere e instale a nova versão do pacote:

```
debuild -uc -us
sudo apt install ../policorp-linux-welcome_2.1.Policorp-6_*.deb
```

Depois da instalação, encerre e abra novamente o aplicativo pelo lançador para usar a versão atualizada.

A versão mostrada na janela Sobre é lida do `debian/changelog` no checkout durante o desenvolvimento. No pacote instalado, o aplicativo consulta a versão registrada pelo `dpkg-query` e, se necessário, tenta ler `changelog.gz` ou `changelog.Debian.gz` em `/usr/share/doc/policorp-linux-welcome/`. Se nenhuma fonte válida estiver disponível, mostra `Não disponível`.

O perfil de apresentação é informado ao inicializador com `--oem vaio`, `--oem positivo` ou `--oem policorp` (também aceita letras maiúsculas). Quando `--oem` não é fornecido, o inicializador procura `oem-vaio` e `oem-positivo` na saída completa de `dpkg -l`, com prioridade para VAIO e fallback para Policorp; se a consulta falhar ou não houver correspondência, usa Policorp. Um `--oem` explícito prevalece e não dispara a detecção. A execução direta de `src/app.py` continua usando Policorp quando o perfil não é informado. O perfil selecionado define os links da página principal, incluindo LinkedIn e YouTube; o desenvolvedor na janela Sobre permanece fixo como `Policorp Tecnologia Ltda`. Em Informações do Sistema, VAIO e Positivo prevalecem quando informados; no perfil padrão `policorp`, a empresa é obtida de `/sys/class/dmi/id/sys_vendor`, como no legado: fabricantes reconhecidos são exibidos como `VAIO` ou `Positivo Tecnologia SA`, os demais mantêm o nome retornado pelo sistema e, se a leitura falhar ou estiver vazia, é exibido `Policorp Tecnologia`.

Ao confirmar o fechamento, o aplicativo procura `oem-data-sender` na saída completa de `dpkg -l` e, se encontrar essa sequência, tenta gravar `0` seguido de uma quebra de linha em `/opt/.sender`, como no legado. A caixa “Enviar informações do Sistema” não controla essa gravação; o arquivo é apenas uma sinalização ao componente externo, e o projeto não inclui o `oem-data-sender` nem confirma que dados foram enviados. Falhas na consulta ou na gravação são registradas, mas não impedem o fechamento.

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