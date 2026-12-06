/-
  DRP_Formal_Verification_v18.lean
  Формальная верификация «Метода датированной записи» и ядра CaseCompiler v18.2.0-Sovereign-Tribunal
  Автор и правообладатель: Ветлугина Ирина Владимировна (Irina Vetlugina), г. Самара, РФ
  Приоритет: Роспатент ЕПГУ № 8555522882 (02.12.2026), АО «НРИС» № 852-137-831 (20.11.2026)
  CERN Zenodo: DOI 10.5281/zenodo.24516089 (v1) / DOI 10.5281/zenodo.24644531 (v2)
-/

namespace CaseCompilerV18

/-- Пять обязательных падежно-ролевых опор и граничные условия Dated Record Method -/
structure DatedRecordSlots where
  hasNominativeAgent   : Bool  -- 1. Именительный (живой/юридический субъект с ИНН / USCC)
  hasInstrumentalValue : Bool  -- 2. Творительный (сумма и валюта / такты оплаты)
  hasLocativeAnchor    : Bool  -- 3. Предложный (договор / акт-основание ∈ σ(O))
  hasDativeBeneficiary : Bool  -- 4. Дательный (выгодоприобретатель после сделки)
  hasClosedWindow      : Bool  -- 5. Окно сверки [t1, t2] закрыто в срок (t1 ≤ t2)
  crossedCreatorBound  : Bool  -- Граница творца: действие вышло во внешнюю позицию σ(O) (иначе 0)
  isPseudoAgent        : Bool  -- Клетка 11: подмена субъекта алгоритмом/системой
  isAgentlessPassive   : Bool  -- Клетка 14: пустое кресло (пассив без творительного падежа)
  oracleAttested       : Bool  -- Заверение Наблюдателем σ(O) (1С / ЭДО / ФНС)
  deriving Repr, DecidableEq

/-- Условие легального акта E+ (формула: Ω(T) --[акт σ(O)]--> E ∈ σ(O)) -/
def isVerifiedAct (r : DatedRecordSlots) : Bool :=
  r.crossedCreatorBound &&
  r.hasNominativeAgent &&
  r.hasInstrumentalValue &&
  r.hasLocativeAnchor &&
  r.hasDativeBeneficiary &&
  r.hasClosedWindow &&
  (!r.isPseudoAgent) &&
  (!r.isAgentlessPassive) &&
  r.oracleAttested

/-- Теорема 1 (Полнота 5 опор): без любой из 5 опор акт E+ невозможен -/
theorem theorem_five_slots_mandatory (r : DatedRecordSlots)
    (h : isVerifiedAct r = true) :
    r.hasNominativeAgent = true ∧
    r.hasInstrumentalValue = true ∧
    r.hasLocativeAnchor = true ∧
    r.hasDativeBeneficiary = true ∧
    r.hasClosedWindow = true := by
  unfold isVerifiedAct at h
  simp [Bool.and_eq_true] at h
  exact ⟨h.1.1.1.1.1.1.1.2, h.1.1.1.1.1.1.2, h.1.1.1.1.1.2, h.1.1.1.1.2, h.1.1.1.2⟩

/-- Теорема 2 (Запрет Клетки 11): псевдоагент («система решила») всегда блокируется -/
theorem theorem_pseudo_agent_blocked (r : DatedRecordSlots)
    (hp : r.isPseudoAgent = true) :
    isVerifiedAct r = false := by
  unfold isVerifiedAct
  simp [hp]

/-- Теорема 3 (Обязательность Наблюдателя σ(O)): без заверения Оракула акт не закрыт -/
theorem theorem_oracle_required (r : DatedRecordSlots)
    (ho : r.oracleAttested = false) :
    isVerifiedAct r = false := by
  unfold isVerifiedAct
  simp [ho]

/-- Теорема 4 (Граница творца — ноль `0`): внутренний замысел без сдвига σ(O) не является актом E+ -/
theorem theorem_creator_boundary_zero (r : DatedRecordSlots)
    (hb : r.crossedCreatorBound = false) :
    isVerifiedAct r = false := by
  unfold isVerifiedAct
  simp [hb]
/-- Теорема 5 (Запрет Клетки 14 — пустое кресло): страдательный залог без исполнителя блокируется -/
theorem theorem_agentless_passive_blocked (r : DatedRecordSlots)
    (hpas : r.isAgentlessPassive = true) :
    isVerifiedAct r = false := by
  unfold isVerifiedAct
  simp [hpas]

/-- Структура многодокументной сверки Договор -> Закрывающий Акт (E++) -/
structure ContractToActCheck where
  contractAmount : Nat
  actAmount      : Nat
  sameCurrency   : Bool
  withinWindow   : Bool
  deriving Repr, DecidableEq

def isReconciledEPlusPlus (c : ContractToActCheck) : Bool :=
  decide (c.actAmount ≤ c.contractAmount) && c.sameCurrency && c.withinWindow

/-- Теорема 6 (Потолок бюджета E++): акт свыше суммы договора гарантированно блокируется -/
theorem theorem_act_cannot_exceed_contract (c : ContractToActCheck)
    (hex : c.actAmount > c.contractAmount) :
    isReconciledEPlusPlus c = false := by
  unfold isReconciledEPlusPlus
  have hnot : ¬ (c.actAmount ≤ c.contractAmount) := Nat.not_le_of_gt hex
  simp [hnot]

/-- Структура атомарного PvP-клиринга БРИКС (CNY <-> RUB) -/
structure BricsAtomicSwap where
  ruLegVerified : Bool
  cnLegVerified : Bool
  sm3HashLocked : Bool
  deriving Repr, DecidableEq

def isAtomicSettled (s : BricsAtomicSwap) : Bool :=
  s.ruLegVerified && s.cnLegVerified && s.sm3HashLocked

/-- Теорема 7 (Атомарность БРИКС PvP): клиринг не пройдёт без обеих ног и печати SM3 -/
theorem theorem_brics_pvp_atomicity (s : BricsAtomicSwap)
    (h : isAtomicSettled s = true) :
    s.ruLegVerified = true ∧ s.cnLegVerified = true ∧ s.sm3HashLocked = true := by
  unfold isAtomicSettled at h
  simp [Bool.and_eq_true] at h
  exact ⟨h.1.1, h.1.2, h.2⟩

end CaseCompilerV18
