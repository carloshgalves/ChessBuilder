import type {Key,ReactNode} from 'react'

type Row={key:Key,cells:ReactNode[]}

export default function ResponsiveTable({columns,rows}:{columns:string[],rows:Row[]}){
 return <table className="responsive-table" role="table">
  <thead role="rowgroup"><tr role="row">
   {columns.map(column=><th key={column} scope="col" role="columnheader">{column}</th>)}
  </tr></thead>
  <tbody role="rowgroup">{rows.map(({key,cells})=><tr key={key} role="row">
   {columns.map((column,index)=><td key={column} role="cell">
    <span className="responsive-table-label" aria-hidden="true">{column}</span>
    <div>{cells[index]}</div>
   </td>)}
  </tr>)}</tbody>
 </table>
}
