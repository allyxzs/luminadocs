const groups = [
  ['src/core','Núcleo','python',['engine.py','graph.py','symbols.py','resolver.py','metrics.py']],
  ['src/adapters','Conectores','python',['github.py','git.py','filesystem.py','treesitter.py']],
  ['src/api','Interface HTTP','python',['main.py','routes.py','schemas.py','jobs.py']],
  ['src/ui','Interface','typescript',['App.tsx','Atlas.tsx','Inspector.tsx','Sidebar.tsx','hooks.ts']],
  ['tests','Verificação','python',['test_graph.py','test_parser.py','test_api.py']]
]
const nodes = groups.flatMap(([group, , language, files], gi) => files.map((file, fi) => ({id:`${group}/${file}`,label:file,path:`${group}/${file}`,group,kind:'file',language,centrality:gi===0 && fi<2 ? .85-fi*.12 : gi===3 && fi===1 ? .68 : .16+((gi*3+fi*5)%8)/20,change_count:4+((gi*7+fi*11)%27),size:340+((gi*137+fi*241)%1700)})))
const idx = Object.fromEntries(nodes.map(n=>[n.label,n.id]))
const pairs = [
  ['engine.py','graph.py'],['engine.py','resolver.py'],['engine.py','metrics.py'],['graph.py','symbols.py'],['graph.py','resolver.py'],['graph.py','routes.py'],['symbols.py','treesitter.py'],['resolver.py','github.py'],['resolver.py','filesystem.py'],['metrics.py','git.py'],['main.py','routes.py'],['routes.py','schemas.py'],['routes.py','jobs.py'],['routes.py','engine.py'],['jobs.py','github.py'],['App.tsx','Atlas.tsx'],['App.tsx','Sidebar.tsx'],['App.tsx','Inspector.tsx'],['Atlas.tsx','hooks.ts'],['Atlas.tsx','graph.py'],['Sidebar.tsx','hooks.ts'],['test_graph.py','graph.py'],['test_parser.py','treesitter.py'],['test_api.py','routes.py']
]
const edges = pairs.map(([a,b],i)=>({source:idx[a],target:idx[b],kind:'import',weight:1+(i%4)}))
edges.push({source:idx['graph.py'],target:idx['Atlas.tsx'],kind:'cochange',weight:8,confidence:.78},{source:idx['routes.py'],target:idx['test_api.py'],kind:'cochange',weight:6,confidence:.7},{source:idx['engine.py'],target:idx['metrics.py'],kind:'cochange',weight:5,confidence:.66})
export default {repository:{name:'luminadocs',owner:'allyxzs',url:'https://github.com/allyxzs/luminadocs'},summary:{files:nodes.length,modules:groups.length,links:edges.length,hotspots:3,cochange_pairs:3,commits_analyzed:84,parsing:'exemplo'},nodes,edges,hotspots:[{path:'src/core/engine.py',score:.92,dependencies:6,dependents:8,change_count:28},{path:'src/core/graph.py',score:.84,dependencies:4,dependents:7,change_count:23},{path:'src/api/routes.py',score:.71,dependencies:5,dependents:4,change_count:19}],cochanges:[{source:idx['graph.py'],target:idx['Atlas.tsx'],count:8,confidence:.78},{source:idx['routes.py'],target:idx['test_api.py'],count:6,confidence:.7},{source:idx['engine.py'],target:idx['metrics.py'],count:5,confidence:.66}],warnings:[]}
