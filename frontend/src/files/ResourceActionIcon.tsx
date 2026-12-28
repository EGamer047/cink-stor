const actionPaths={edit:"M4 20l4-1L21 6l-4-4L4 15z",remove:"M4 7h16M9 7V3h6v4M6 7l1 14h10l1-14",test:"M10 13a5 5 0 0 0 7.07 0l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.72M14 11a5 5 0 0 0-7.07 0l-3 3A5 5 0 0 0 11 21.07l1.72-1.72",access:"M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z"};
export function ActionIcon({name}:{name:keyof typeof actionPaths}) {
 return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={actionPaths[name]}/></svg>
}
