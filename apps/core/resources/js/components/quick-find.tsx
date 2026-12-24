import { router, usePage } from '@inertiajs/react';
import { Moon, Plus, Search, Sun } from 'lucide-react';
import * as React from 'react';
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogTitle,
} from '@/components/ui/dialog';
import { visibleNav } from '@/components/workspace-nav';
import { useAppearance } from '@/hooks/use-appearance';
import { cn } from '@/lib/utils';

/** Jump to any page from the keyboard: Ctrl+K, or Cmd+K on a Mac. */
export function QuickFind() {
    const role = usePage<{ auth: { role?: string } }>().props.auth.role;
    const { resolvedAppearance, updateAppearance } = useAppearance();
    const [open, setOpen] = React.useState(false);
    const [query, setQuery] = React.useState('');
    const [index, setIndex] = React.useState(0);
    const isDark = resolvedAppearance === 'dark';

    React.useEffect(() => {
        const onKeyDown = (event: KeyboardEvent) => {
            if (
                event.key.toLowerCase() === 'k' &&
                (event.metaKey || event.ctrlKey)
            ) {
                event.preventDefault();
                setOpen((isOpen) => !isOpen);
            }
        };
        window.addEventListener('keydown', onKeyDown);

        return () => window.removeEventListener('keydown', onKeyDown);
    }, []);

    const commands = [
        ...visibleNav(role).flatMap((group) =>
            group.items.map((item) => ({
                title: item.title,
                hint: group.label,
                icon: item.icon,
                words: `${item.title} ${group.label} ${item.keywords ?? ''}`,
                run: () => router.visit(item.href),
            })),
        ),
        ...(role === 'admin'
            ? [
                  {
                      title: 'Create a campaign',
                      href: '/dashboard/campaigns/create',
                  },
                  {
                      title: 'Create a template',
                      href: '/dashboard/templates/create',
                  },
                  {
                      title: 'Build an automation',
                      href: '/dashboard/automations/create',
                  },
              ].map((action) => ({
                  title: action.title,
                  hint: 'Action',
                  icon: Plus,
                  words: `${action.title} new add`,
                  run: () => router.visit(action.href),
              }))
            : []),
        {
            title: isDark ? 'Use the light theme' : 'Use the dark theme',
            hint: 'Action',
            icon: isDark ? Sun : Moon,
            words: 'theme appearance light dark mode',
            run: () => updateAppearance(isDark ? 'light' : 'dark'),
        },
    ];
    const terms = query.toLowerCase().split(/\s+/).filter(Boolean);
    const results = commands.filter((command) =>
        terms.every((term) => command.words.toLowerCase().includes(term)),
    );

    const run = (command?: (typeof commands)[number]) => {
        if (!command) {
            return;
        }

        setOpen(false);
        command.run();
    };

    const onKeyDown = (event: React.KeyboardEvent) => {
        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            event.preventDefault();
            const step = event.key === 'ArrowDown' ? 1 : -1;
            const next = results.length
                ? (index + step + results.length) % results.length
                : 0;
            setIndex(next);
            document
                .getElementById(`quick-find-${next}`)
                ?.scrollIntoView({ block: 'nearest' });
        }

        if (event.key === 'Enter') {
            event.preventDefault();
            run(results[index]);
        }
    };

    return (
        <>
            <button
                type="button"
                onClick={() => setOpen(true)}
                className="flex size-10 items-center justify-center gap-2 rounded-lg text-sm text-muted-foreground outline-hidden transition-colors hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring lg:w-64 lg:justify-start lg:border lg:bg-card lg:px-3"
            >
                <Search className="size-5 lg:size-4" />
                <span className="sr-only lg:not-sr-only">Find a page</span>
                <kbd className="ml-auto hidden rounded border bg-muted px-1.5 font-sans text-2xs lg:block">
                    Ctrl K
                </kbd>
            </button>
            <Dialog
                open={open}
                onOpenChange={(isOpen) => {
                    setOpen(isOpen);
                    setQuery('');
                    setIndex(0);
                }}
            >
                <DialogContent className="top-4 translate-y-0 gap-0 overflow-hidden p-0 sm:top-[14vh] sm:max-w-xl">
                    <DialogTitle className="sr-only">Find a page</DialogTitle>
                    <DialogDescription className="sr-only">
                        Type a page or an action, then press Enter.
                    </DialogDescription>
                    <div className="flex items-center gap-3 border-b px-4 pr-12">
                        <Search className="size-4.5 shrink-0 text-muted-foreground" />
                        <input
                            role="combobox"
                            aria-expanded="true"
                            aria-controls="quick-find-results"
                            aria-activedescendant={
                                results.length
                                    ? `quick-find-${index}`
                                    : undefined
                            }
                            aria-label="Find a page"
                            value={query}
                            onChange={(event) => {
                                setQuery(event.target.value);
                                setIndex(0);
                            }}
                            onKeyDown={onKeyDown}
                            placeholder="Where do you want to go?"
                            className="h-14 w-full bg-transparent text-base outline-none placeholder:text-muted-foreground"
                        />
                    </div>
                    <div
                        id="quick-find-results"
                        role="listbox"
                        aria-label="Results"
                        className="max-h-[60dvh] overflow-y-auto p-2"
                    >
                        {results.map((command, position) => (
                            <div
                                key={command.title}
                                id={`quick-find-${position}`}
                                role="option"
                                aria-selected={position === index}
                                onClick={() => run(command)}
                                onMouseMove={() => setIndex(position)}
                                className={cn(
                                    'flex min-h-11 cursor-pointer items-center gap-3 rounded-lg px-3 text-sm',
                                    position === index &&
                                        'bg-accent text-accent-foreground',
                                )}
                            >
                                <command.icon className="size-4.5 shrink-0" />
                                <span className="font-medium">
                                    {command.title}
                                </span>
                                <span className="ml-auto text-xs text-muted-foreground">
                                    {command.hint}
                                </span>
                            </div>
                        ))}
                        {results.length === 0 && (
                            <p className="px-3 py-8 text-center text-sm text-muted-foreground">
                                No page matches that. Try a shorter word, such
                                as “chat”.
                            </p>
                        )}
                    </div>
                </DialogContent>
            </Dialog>
        </>
    );
}
