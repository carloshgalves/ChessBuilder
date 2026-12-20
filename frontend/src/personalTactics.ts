export const personalTactics = {
 correction: {label:'Corrigir meu erro', description:'Jogue antes do erro, pelo seu lado.'},
 refutation: {label:'Entender a refutação', description:'Jogue depois do erro, pelo lado do adversário.'},
} as const

export type PersonalObjective = keyof typeof personalTactics
