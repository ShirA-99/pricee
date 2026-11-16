import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Platform } from 'react-native';

import { compareImageUrl, compareLink } from '@/api/client';

import { photoFromFile, startPhotoComparison } from './photos';

const MARKETPLACE_LINK = /^https?:\/\/([a-z0-9-]+\.)*(shopee\.com\.my|shp\.ee|lazada\.com\.my)\//i;

export type DropState = { dragging: boolean; busy: string | null; error: string | null };

function firstUrl(text: string): string | null {
  const line = text.split(/\r?\n/).map((l) => l.trim()).find((l) => l && !l.startsWith('#'));
  return line && /^https?:\/\//i.test(line) ? line : null;
}

function imageFile(list: FileList | null | undefined): File | null {
  return Array.from(list ?? []).find((f) => f.type.startsWith('image/')) ?? null;
}

function isTyping(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  return !!el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.isContentEditable);
}

/**
 * Web only: drop a photo, a product link or an image link anywhere on the page, or paste a photo with
 * Ctrl+V, and the matching comparison starts. Typing and pasting text into fields works as usual.
 */
export function useImageDrop(): DropState & { dismiss: () => void } {
  const [state, setState] = useState<DropState>({ dragging: false, busy: null, error: null });

  useEffect(() => {
    if (Platform.OS !== 'web' || typeof document === 'undefined') return;
    let depth = 0;

    const start = async (label: string, run: () => Promise<void>) => {
      setState({ dragging: false, busy: label, error: null });
      try {
        await run();
        setState({ dragging: false, busy: null, error: null });
      } catch (e) {
        setState({ dragging: false, busy: null, error: e instanceof Error ? e.message : String(e) });
      }
    };

    const handleFile = (file: File) => {
      const { image, error } = photoFromFile(file);
      if (error || !image) {
        setState({ dragging: false, busy: null, error: error ?? 'That file can’t be used.' });
        return;
      }
      void start('Searching for your photo…', () => startPhotoComparison(image));
    };

    const handleText = (text: string): boolean => {
      const url = firstUrl(text);
      if (!url) return false;
      if (MARKETPLACE_LINK.test(url)) {
        void start('Comparing that product…', async () => {
          const jobId = await compareLink(url);
          router.push({ pathname: '/results/[jobId]', params: { jobId, url } });
        });
      } else {
        void start('Fetching that image…', async () => {
          const jobId = await compareImageUrl(url);
          router.push({ pathname: '/results/[jobId]', params: { jobId } });
        });
      }
      return true;
    };

    const carriesSomething = (e: DragEvent) =>
      Array.from(e.dataTransfer?.types ?? []).some((t) => t === 'Files' || t === 'text/uri-list');

    const onEnter = (e: DragEvent) => {
      if (!carriesSomething(e)) return;
      e.preventDefault();
      depth += 1;
      setState((s) => (s.dragging ? s : { ...s, dragging: true, error: null }));
    };
    const onOver = (e: DragEvent) => {
      if (!carriesSomething(e)) return;
      e.preventDefault(); // allow dropping
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
    };
    const onLeave = () => {
      depth = Math.max(0, depth - 1);
      if (depth === 0) setState((s) => ({ ...s, dragging: false }));
    };
    const onDrop = (e: DragEvent) => {
      if (!carriesSomething(e)) return;
      e.preventDefault();
      depth = 0;
      const data = e.dataTransfer;
      const file = imageFile(data?.files);
      if (file) return handleFile(file);
      const text = data?.getData('text/uri-list') || data?.getData('text/plain') || '';
      if (!handleText(text)) setState({ dragging: false, busy: null, error: 'Drop a photo, a product link or an image.' });
    };
    const onPaste = (e: ClipboardEvent) => {
      const file = imageFile(e.clipboardData?.files);
      if (file) {
        e.preventDefault();
        handleFile(file);
        return;
      }
      if (isTyping(e.target)) return; // pasting text into a field works as usual
      if (handleText(e.clipboardData?.getData('text/plain') ?? '')) e.preventDefault();
    };

    document.addEventListener('dragenter', onEnter);
    document.addEventListener('dragover', onOver);
    document.addEventListener('dragleave', onLeave);
    document.addEventListener('drop', onDrop);
    document.addEventListener('paste', onPaste);
    return () => {
      document.removeEventListener('dragenter', onEnter);
      document.removeEventListener('dragover', onOver);
      document.removeEventListener('dragleave', onLeave);
      document.removeEventListener('drop', onDrop);
      document.removeEventListener('paste', onPaste);
    };
  }, []);

  return { ...state, dismiss: () => setState((s) => ({ ...s, error: null })) };
}
