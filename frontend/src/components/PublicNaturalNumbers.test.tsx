// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import type { Symbol } from '../api/types'
import { formulasApi } from '../api/formulas'
import { CommandProvider } from '../commands/CommandProvider'
import { getLanguage, setLanguage } from '../i18n/language'
import { publicSetCopy } from '../i18n/translate'
import { FormulaEditor } from './FormulaEditor/FormulaEditor'
import { Latex } from './Latex'
import { inferDefinitionKind } from './DefinitionKind/definitionKindInference'
import { buildSymbolCompletionItems, renderLatex, serialize, tokensToTree } from './FormulaEditor/model'
import fixture from '../test/fixtures/public-natural-numbers.json'
const symbols = fixture.symbols as Symbol[]
const byId = new Map(symbols.map(s => [s.id, s]))
afterEach(() => { cleanup(); vi.restoreAllMocks() })
it('renders all requested statements and nested terms without token loss', () => {
  for (const sample of fixture.samples) {
    const parsed = tokensToTree(sample.tokens, byId)
    expect(parsed.ok, sample.text).toBe(true)
    expect(serialize(parsed.tree)?.tokens.map(t => ({symbol_id:t.symbol_id ?? null,de_bruijn_index:t.de_bruijn_index ?? null}))).toEqual(sample.tokens)
    const latex=renderLatex(parsed.tree,byId)
    expect(latex).not.toContain('square')
    const view=render(<Latex>{latex}</Latex>)
    expect(view.container.querySelector('.katex-error'),sample.text).toBeNull()
    expect(view.container.querySelector('.katex'),sample.text).not.toBeNull()
    view.unmount()
  }
  expect(inferDefinitionKind([], 'term')).toBe('function')
  expect(renderLatex(tokensToTree(fixture.samples[0].tokens,byId).tree,byId)).toBe('0')
})
it('offers the natural-number symbols in completion', () => {
  const items=buildSymbolCompletionItems(symbols,new Map(),{})
  for (const name of ['0','succ','ω','rec','1','+','·','^','Add','Mul']) expect(items.some(i=>i.insertionSpelling===name)).toBe(true)
})
it.each([
  '0 ∈ ω',
  'succ(n) ∈ ω',
  'φ¹(0)',
  'IsMap(rec(X, a, g), ω, X)',
  'ev(rec(X, a, g), succ(n)) = ev(g, ev(rec(X, a, g), n))',
  "(n + m) + k = n + (m + k)",
  "n · (m + k) = (n · m) + (n · k)",
  "(n ^ m) ^ k = n ^ (m · k)",
  "m ∈ n ↔ (∃ k. (k ∈ ω ∧ n = m + succ(k)))",
])('enters and round-trips %s in the formula editor', async text => {
  const sample = fixture.samples.find(candidate => candidate.text === text)!
  const parse=vi.spyOn(formulasApi,'parse').mockResolvedValue({tokens:sample.tokens,formula_id:null})
  const print=vi.spyOn(formulasApi,'print').mockResolvedValue({text:sample.printed})
  const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:Infinity}}})
  client.setQueryData(['symbols','with-usage'],symbols)
  client.setQueryData(['symbol-aliases'],[])
  client.setQueryData(['formula-types'],[])
  client.setQueryData(['workspace','info'],null)
  const view=render(<MemoryRouter><QueryClientProvider client={client}><CommandProvider><FormulaEditor /></CommandProvider></QueryClientProvider></MemoryRouter>)
  fireEvent.change(view.container.querySelector('textarea')!,{target:{value:sample.text}})
  await waitFor(()=>expect(parse).toHaveBeenCalledWith(sample.text,{}))
  await waitFor(()=>expect(print).toHaveBeenCalledWith(sample.tokens))
  await waitFor(()=>expect(view.container.querySelector('.katex')).not.toBeNull())
  expect(screen.queryByRole('alert')).toBeNull()
})

const definitionCopy = [
  ['6dd70783-cf7d-5a72-86e8-c883933e80d9', '一 1'],
  ['58e7abce-6cf9-502f-8aa4-8f7bce4a2d50', '加法 +'],
  ['a7b4a6e2-802a-5b73-9e8f-a57e2ef2cc04', '乗法 ·'],
  ['c4a37461-cacb-5fdc-906c-7e1af3af7247', '冪 ^'],
  ['e13cc43f-b043-5b3e-924e-4024d2caa1ff', '加法の写像 Add'],
  ['bd1fbbed-f2cc-5c3f-89a5-ffef124ba4cf', '乗法の写像 Mul'],
  ['33e28016-4c11-5ec6-add9-78bd6bcd8048', '零 0'],
  ['efc6dbb6-507c-5e77-a2e1-94519da13976', '後続 succ'],
  ['b9e8d50b-5c88-544f-9c84-6e1461121c44', '自然数全体 ω'],
  ['34f5be14-1133-524c-b231-2457a1b60a25', '再帰写像 rec'],
] as const
const arithmeticTheoremIds = [
  '8d5e427b-4224-5bd8-b75a-45abb6f90a01',
  'cc654675-6125-5134-a6d6-205c6fe7eb40',
  '01215f86-d3d0-59a9-8676-d1c8d5f3deb8',
  '158dba2d-dc7e-571c-9aeb-c45196c4b971',
  '99f7c355-d74b-5e9a-a1ba-189d722c0037',
  'dec98f88-bc44-513c-8f05-15715c16c5da',
  '285f08e5-ee3b-56a8-9b28-0b3d1bc052bd',
  '6d32545e-f0bf-576e-9bf6-c87805e0e10c',
  '8f8c6a74-9768-559f-a421-59aa6cea324b',
  '5eba0e28-b49d-535b-9759-bd8bd72c7767',
  '493a9a0b-27ff-58c9-a783-58e2d4129f98',
  '39980e5d-d8c0-5f34-9693-4f8c76fd6757',
  'c87ec62f-8ea8-5398-93c2-59a780f286a3',
  'ac7a41a3-36e6-5a57-b43c-b07e4e4cb1f9',
  '414401fd-530f-5e44-862a-19cf07dd081a',
  '32406258-069a-5fe8-bc76-ed074276504b',
  '243ba816-bf30-565e-a248-39c31b4a515d',
  'c959348c-63bb-575d-9452-b87ba73326a4',
  'c6159942-0113-50aa-881c-b616f8cd0a86',
  '5ae579b3-888a-50b8-978d-9d1c03aeb444',
  'f86b977f-77c0-5166-a230-1cbdd485fbbd',
  '37d9c378-32cd-57fc-bdaa-a801d8982ae4',
  'e815c708-1d6e-50e7-8959-88202b454a94',
  'c67ed889-449c-5777-8187-e09c54f59703',
  'ee57693f-82e7-5a5d-92e9-791a92943ccb',
  '3064823f-b638-5d24-9208-b074f5481f5d',
  '9c3ff2f8-54e5-56e2-bb82-143fa42d36b0',
  '4acaed42-308d-5bc1-9472-6297cc1d53aa',
  '89369556-b835-55e6-92f8-ba8560d53241',
  '31ab44ed-e384-5b23-91b9-d5a677ff4bcf',
  '840e4158-6093-5c8b-ac3e-6869705809d7',
  'ab9fa9b5-ee81-58fc-ac99-7f4b92f62346',
  '713d22b1-6672-5a86-b8e9-5601c5ff930e',
  '3113cfdb-f003-5db5-977d-3237e929ba16',
  '0e1802c1-2d93-5109-8cf4-07c844032bea',
  '6e444eaa-b0ad-5c4a-a48b-7384c55958c7',
  'cad042ee-edb5-577b-a3a6-f1ef64549358',
  '09d3a0d1-98aa-5311-8d45-4bec8704d5fb',
  '03c6c047-4c13-590a-bd07-0a794d70b2e4',
  'aecc1115-3609-59f9-90d0-6a1aa16d6ee0',
  'f0d09ee9-3355-53e6-bf49-d37a6f624083',
  'c59db9cd-b051-5b15-8e60-cf69ab0b1806',
  '3ff2045e-d7a6-5041-a99f-813eabbdfd33',
  '923118fd-4a3c-5d7f-a9de-224b7c0e0102',
  '9a26db12-aa11-5372-b30d-7b6e5e8c29f3',
  '28c6a8d9-fcc4-5f96-92d3-ffb214408b60',
  '60778c81-916f-5ab2-aaab-5dfdb6b28548',
  '987954d6-eb61-56ff-8759-6bf1e4041793',
  '26c68db0-c11f-5d8b-89c2-b54c0338e47d',
  'ddbf23fd-1205-5490-9728-a0a4f14dd376',
  '4160eaba-fd5c-5562-8b6b-d25954c8f1b1',
  '345406cb-6fff-5c00-9ed5-52dc5a44f989',
  '7224f664-af8e-5655-bdee-2f5a790d6632',
  'f11fc10e-7ae6-500f-a8ee-a2ac683f14fe',
  'a5159986-6fc6-5edb-8125-5ee3d7db9a3f',
]

const theoremIds = [
  ...arithmeticTheoremIds,
  'bf117283-a1ab-51c2-a78b-000632aca336',
  '20cfcfa8-5ff4-515d-a357-c798169b387f',
  '59f6ea70-4d7f-5654-bae1-3fcc0a937ca5',
  '8c51d0ba-53c0-5aba-9f27-eeb02a4751c5',
  'a8621cca-1f0e-57d7-b99f-92777d5660fc',
  '875bcee1-53db-5eb4-a6af-df9612aa1154',
  '739a293b-c89c-5b85-b095-4c2e7ac63ef4',
  'ab8bbbc3-d7c2-5efd-8a28-710044465d4e',
  '0c89d5f9-d2fc-5512-98e9-7fb3e497e2c1',
  '5b7f495d-6c19-5459-aa0b-38399925029f',
  'd953e91d-74ab-5243-ae50-aa35908ad30c',
  '2c879520-54a0-5d0a-985c-51d5eb1ca396',
  'c75394d7-0f9f-592f-8538-bfdf54e93aba',
  '039a067f-d77a-52f3-8112-1790bdb69e78',
  'a1698994-586e-5226-9848-139752bad114',
  'e3d4de7c-9d6d-5b17-8756-82594c043a77',
  '82e107fb-d066-5477-a2a7-96da99db06e8',
  '23d6ce1a-5e00-5f7f-836f-d948810ebfca',
  '6a2d4673-f80a-57cf-af1d-71c13c3503ba',
  '5e7d7fe8-4302-5ccb-abee-28a652d50591',
  '9b08bba7-3c3e-57a8-a5fa-8bf403abe049',
  '90fdb219-1185-5fcb-9c69-0fb1607cfd77',
  '9274e9e3-6b44-57cd-bdde-14fa24763da6',
  'ef079728-4cda-54cd-8656-513e5215fc41',
  '9d620903-a4a9-5994-8a41-3dc8be6418c6',
  '0f6ab6a8-b15b-56e1-8057-1df49003cfcf',
  '7feb5f32-bb35-5c54-8221-686abcd09b89',
  'e3a3a8bf-f56a-57c2-83ce-510aa1681d3b',
  '5f52280b-2625-5426-8480-8f087be72f4d',
  'b0c29b72-5318-57d4-883b-f4bc55aeaf26',
  'f5d4eb65-0077-5655-8153-6d834b8d58f8',
  '573446b1-9ab9-5cb9-84da-af400fe3235b',
  '3c23877a-a688-5b24-96df-6e78805e35fd',
  '2be29f6e-efbc-567f-888e-a969105c3313',
  'd7ca7e22-7da1-54ee-bf91-5dcc2a2c129c',
  '42051ecf-3404-5458-bc4f-1fd1a1db5444',
  '6201d2e3-512d-5dab-92ea-4f48987c1a3f',
  '9f75fa01-ffd8-5536-8063-2219fd76aa6f',
  '9fbacc32-b93f-5a43-ade2-5cf2f56a5ccf',
  '91164a7e-1bdb-503d-bf6b-7f7b614600df',
  '41e3469c-eba6-5786-bf80-b13b45593ace',
  '04d104d2-6c30-527a-adeb-0812c41a1778',
]

it.each(['ja', 'en'] as const)('provides natural number detail copy in %s', language => {
  const previousLanguage = getLanguage()
  setLanguage(language)
  try {
    const publicIds = [...definitionCopy.map(([id]) => id), ...theoremIds]
    for (const id of publicIds) {
      const copy = publicSetCopy(id)
      expect(copy, id).toBeDefined()
      expect(copy?.name.trim(), id).toBeTruthy()
      expect(copy?.description.trim(), id).toBeTruthy()
      const { name, description } = copy!
      const shortName = name.replace(/^Natural numbers: /, '')
      for (const punctuation of ['。', '.']) {
        expect(description, id).not.toBe(name + punctuation)
        expect(description, id).not.toBe(shortName + punctuation)
      }
    }
    if (language === 'ja') {
      for (const [id, name] of definitionCopy) {
        expect(publicSetCopy(id)?.name).toBe(name)
      }
    }
  } finally {
    setLanguage(previousLanguage)
  }
})

it('describes all arithmetic theorems in words in both languages', () => {
  const previousLanguage = getLanguage()
  try {
    for (const language of ['ja', 'en'] as const) {
      setLanguage(language)
      for (const id of arithmeticTheoremIds) {
        const description = publicSetCopy(id)?.description ?? ''
        expect(description, id).not.toMatch(/\{\|\}|のもとで、|[∀∃]|^If\s+\w+\s*∈\s*ω/)
      }
    }
  } finally {
    setLanguage(previousLanguage)
  }
})

it.each(fixture.arithmeticDisplayCases)('renders $text with the expected TeX grouping', sample => {
  const tree = tokensToTree(sample.tokens, byId)
  expect(tree.ok).toBe(true)
  const latex = renderLatex(tree.tree, byId)
  expect(latex).toBe(sample.expected_latex)
  const view = render(<Latex>{latex}</Latex>)
  expect(view.container.querySelector('.katex-error')).toBeNull()
  expect(view.container.querySelector('.katex')).not.toBeNull()
})
