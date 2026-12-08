import React from 'react';

export function ErrorAlert({ error, onClose }: { error: string | null, onClose?: () => void }) {
    if (!error) {
        return null;
    }
    return (
        <div className="alert alert-danger alert-dismissible py-1 px-2 mb-2" role="alert">
            {error}
            {onClose &&
                <button type="button" className="btn-close py-2" aria-label="Close"
                        onClick={onClose}/>}
        </div>
    );
}
