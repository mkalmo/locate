// Placeholder entry point: confirms that the loader, React and
// react-complex-tree work. Replace with the search UI (spec/general.md, section 6).
import React from 'react';
import { createRoot } from 'react-dom';
import { UncontrolledTreeEnvironment, StaticTreeDataProvider, Tree } from 'react-complex-tree';

const items: any = {
    root: { index: 'root', isFolder: true, children: ['demo'], data: '' },
    demo: { index: 'demo', isFolder: true, children: ['file'], data: 'Locate' },
    file: { index: 'file', children: [], data: 'scaffolding works' },
};

function App() {
    return (
        <div className="container py-2">
            <UncontrolledTreeEnvironment dataProvider={new StaticTreeDataProvider(items)}
                                         getItemTitle={item => item.data}
                                         viewState={{ results: { expandedItems: ['demo'] } }}>
                <Tree treeId="results" rootItem="root"/>
            </UncontrolledTreeEnvironment>
        </div>
    );
}

createRoot(document.getElementById('main')).render(<App/>);
