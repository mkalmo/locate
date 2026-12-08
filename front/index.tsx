// Search UI (spec/general.md section 6, spec/stack.md section 7).
import React, { useState } from 'react';
import { createRoot } from 'react-dom';
import { UncontrolledTreeEnvironment, StaticTreeDataProvider, Tree } from 'react-complex-tree';
import { apiCall } from './http.ts';
import { ErrorAlert } from './common.tsx';

// One node of the API response.
type Node = { text: string, href?: string, nodes?: Node[] };

type ItemData = { text: string, href?: string };

const TREE_ID = 'results';
const MAX_EXPANDED_DEPTH = 10;

const TYPES = [
    { value: '', label: 'Both' },
    { value: 'D', label: 'Dir' },
    { value: 'F', label: 'File' },
];

// Flattens the nested API nodes into react-complex-tree's item map. Names
// repeat, so every item gets a generated index.
function toTreeItems(nodes: Node[]) {
    const items: Record<string, any> = {};
    const expanded: string[] = [];
    let counter = 0;

    const add = (node: Node, depth: number): string => {
        const index = `n${counter++}`;
        const children = (node.nodes || []).map(child => add(child, depth + 1));
        const isFolder = children.length > 0;
        items[index] = {
            index,
            isFolder,
            children,
            data: { text: node.text, href: node.href } as ItemData,
        };
        if (isFolder && depth < MAX_EXPANDED_DEPTH) {
            expanded.push(index);
        }
        return index;
    };

    items.root = {
        index: 'root',
        isFolder: true,
        children: nodes.map(node => add(node, 0)),
        data: { text: '' },
    };
    return { items, expanded };
}

function ResultTree({ nodes }: { nodes: Node[] }) {
    const { items, expanded } = toTreeItems(nodes);
    return (
        <UncontrolledTreeEnvironment
            dataProvider={new StaticTreeDataProvider(items)}
            getItemTitle={item => item.data.text}
            viewState={{ [TREE_ID]: { expandedItems: expanded } }}
            defaultInteractionMode="click-arrow-to-expand"
            canSearch={false}
            canSearchByStartingTyping={false}
            canRename={false}
            canDragAndDrop={false}
            renderItemTitle={({ title, item }) => {
                const data = item.data as ItemData;
                if (!data.href) {
                    return <span>{title}</span>;
                }
                return <a href={data.href} onClick={e => e.stopPropagation()}>{title}</a>;
            }}>
            <Tree treeId={TREE_ID} rootItem="root"/>
        </UncontrolledTreeEnvironment>
    );
}

function App() {
    const [query, setQuery] = useState('');
    const [type, setType] = useState('');
    const [result, setResult] = useState<Node[] | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [searchId, setSearchId] = useState(0);
    const [loading, setLoading] = useState(false);

    const search = async (e?: React.FormEvent) => {
        e?.preventDefault();
        setError(null);
        setResult(null);
        setLoading(true);
        try {
            const nodes: Node[] = await apiCall('search', 'GET', null, { query, type });
            setResult(nodes);
            setSearchId(id => id + 1);
        } catch (err: any) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="container py-3" style={{ maxWidth: 900 }}>
            <form onSubmit={search} className="mb-2">
                <div className="mb-2">
                    {TYPES.map(t => (
                        <div className="form-check form-check-inline" key={t.value}>
                            <input className="form-check-input" type="radio" name="type"
                                   id={`type-${t.label}`} value={t.value}
                                   checked={type === t.value}
                                   onChange={() => setType(t.value)}/>
                            <label className="form-check-label" htmlFor={`type-${t.label}`}>
                                {t.label}
                            </label>
                        </div>
                    ))}
                </div>
                <div className="input-group">
                    <input type="text" className="form-control" placeholder="Search for..."
                           autoFocus value={query} onChange={e => setQuery(e.target.value)}/>
                    <button className="btn btn-primary" type="submit" disabled={loading}>Go!</button>
                </div>
            </form>

            <ErrorAlert error={error} onClose={() => setError(null)}/>
            {result !== null && result.length === 0 &&
                <div className="text-body-secondary">No results!</div>}
            {result !== null && result.length > 0 &&
                <ResultTree key={searchId} nodes={result}/>}
        </div>
    );
}

createRoot(document.getElementById('main')).render(<App/>);
