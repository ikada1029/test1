# test1

MagicSpells 3.5 실험용 스펠 모음 (Spigot 1.12.2).

## 필요 플러그인
- MagicSpells 3.5
- EffectLib (1.12.2 지원 버전)

## 스펠
| 파일 | 설명 |
|---|---|
| `MagicSpells/spells-holdaura.yml` | 다이아몬드 검을 들고 있으면 발밑에 화염 원 파티클 |
| `MagicSpells/spells-luna-aura.yml` | 매직 아이템 "루나"(predefined-items)를 들고 있으면 달빛 원 파티클 |
| `MagicSpells/spells-grandiflora.yml` | 화검 그란디플로라: 연주황→하양 꽃잎 테마, 5입력 스킬 + 오라 |
| `MagicSpells/spells-moonblade.yml` | 월광검(가칭): F 로 초승·반월·만월·삭 위상을 바꾸면 모든 입력이 바뀜. 네 위상 모두 반영 |
| `MagicSpells/spells-crossblade.yml` | 십자검(가칭): 한 손 검. 3차원 베기 잔상이 겹쳐 X, +, 米 십자를 이루는 우클릭 5연격 |
| `MagicSpells/spells-dualblade.yml` | 쌍검(가칭): 공간 곳곳에 십자를 새기는 우클릭 5연격, 5타 후 5초 재사용 대기 |
| `MagicSpells/spells-input-template.yml` | 매직 아이템 하나에 우클릭 / 쉬프트+우클릭 / 쉬프트+좌클릭 / 쉬프트 두 번 / F 입력을 연결하는 템플릿 |

## 적용 방법
1. `MagicSpells/` 안의 `spells-*.yml` 파일을 서버의 `plugins/MagicSpells/` 에 복사
2. `/c reload`
3. `/c teach <플레이어> holdaura` (스펠 내부 이름은 콘솔 입력이 편하도록 영어, 게임에 보이는 이름과 문구는 한국어)

## 문제 해결
- `You can't teach that spell.`: 플레이어가 `/c teach`를 쓰면 **본인이 그 스펠을 알고 있어야** 합니다. 서버 **콘솔**에서 `c teach <플레이어> holdaura`를 실행하거나, 권한 `magicspells.grant.holdaura`를 주세요.
- 들고 있지 않아도 파티클이 나오면: 콘솔에 `Problem with modifier`가 있는지 보세요. 조건을 못 읽으면 그 조건은 빠지고 항상 실행됩니다.
  - `holding`은 숫자 ID만 받습니다: `holding 276`, `holding 276:0`, 이름까지 보려면 `holding 276|&b이름` (공백은 `__`).
  - predefined-items 이름으로 검사하려면 `holdingprecise <이름>` (종류·이름·로어 등이 모두 같아야 통과).
- 파티클이 안 나오면: EffectLib 설치 여부와 `particle` 이름(`flame` / `FLAME`)을 확인하세요.

## 보조 도구
`tools/` 에 이펙트 생성 스크립트와 GIF 미리보기 도구가 있습니다. 사용법은 `tools/README.md` 를 보세요.
월광검의 모든 이펙트 미리보기 GIF 는 [`previews/moonblade/`](previews/moonblade/README.md) 에 있습니다.
