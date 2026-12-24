import { User, X } from 'lucide-react';
import * as React from 'react';
import { toast } from 'sonner';
import { jsonHeaders } from '@/lib/csrf';
import type { ContactDetails } from './ConversationList';

interface CustomerDetailsPanelProps {
    contact: ContactDetails | null;
    userName?: string;
    onContactUpdated: (updatedContact: ContactDetails) => void;
    onClose?: () => void;
}

export function CustomerDetailsPanel({
    contact,
    userName = 'Staff Member',
    onContactUpdated,
    onClose,
}: CustomerDetailsPanelProps) {
    const [name, setName] = React.useState('');
    const [phoneNumber, setPhoneNumber] = React.useState('');
    const [email, setEmail] = React.useState('');
    const [companyName, setCompanyName] = React.useState('');
    const [industry, setIndustry] = React.useState('');
    const [leadStage, setLeadStage] = React.useState('New Lead');
    const [internalNotes, setInternalNotes] = React.useState('');
    const [saving, setSaving] = React.useState(false);

    // Sync form when contact prop changes
    React.useEffect(() => {
        if (contact) {
            setName(contact.name || contact.full_name || '');
            setPhoneNumber(contact.phone_number || contact.phone || '');
            setEmail(contact.email || '');
            setCompanyName(contact.company_name || '');
            setIndustry(contact.industry || '');
            setLeadStage(contact.lead_stage || 'New Lead');
            setInternalNotes(contact.internal_notes || contact.notes || '');
        }
    }, [contact]);

    const handleDiscard = () => {
        if (contact) {
            setName(contact.name || contact.full_name || '');
            setPhoneNumber(contact.phone_number || contact.phone || '');
            setEmail(contact.email || '');
            setCompanyName(contact.company_name || '');
            setIndustry(contact.industry || '');
            setLeadStage(contact.lead_stage || 'New Lead');
            setInternalNotes(contact.internal_notes || contact.notes || '');
            toast.info('Form changes reverted');
        }
    };

    const handleSave = async (e?: React.FormEvent) => {
        if (e) {
e.preventDefault();
}

        if (!contact || !contact.id) {
return;
}

        setSaving(true);

        try {
            const res = await fetch(`/api/v1/contacts/${contact.id}`, {
                method: 'PUT',
                headers: jsonHeaders(),
                body: JSON.stringify({
                    name,
                    phone_number: phoneNumber,
                    phone: phoneNumber,
                    email,
                    company_name: companyName,
                    industry,
                    lead_stage: leadStage,
                    internal_notes: internalNotes,
                    notes: internalNotes,
                }),
            });

            if (res.ok) {
                const data = await res.json();
                toast.success('Contact details and internal notes saved successfully');

                if (data.contact) {
                    onContactUpdated(data.contact);
                }
            } else {
                toast.error('Failed to save contact details');
            }
        } catch {
            toast.error('Error saving contact details');
        } finally {
            setSaving(false);
        }
    };

    if (!contact) {
        return (
            <aside className="absolute inset-y-0 right-0 z-20 w-full sm:w-[330px] xl:static shrink-0 h-full shadow-xl xl:shadow-none flex flex-col items-center justify-center p-6 bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 text-center">
                <div className="w-12 h-12 rounded-full bg-slate-100 dark:bg-slate-800 flex items-center justify-center text-slate-400 mb-3">
                    <User className="w-6 h-6 stroke-[1.5]" />
                </div>
                <h4 className="text-xs font-semibold text-foreground">No Contact Selected</h4>
                <p className="text-2xs text-muted-foreground mt-1 max-w-[200px]">
                    Select a conversation thread to view and manage customer details and notes.
                </p>
            </aside>
        );
    }

    const formatLastUpdated = (updatedAt?: string | null) => {
        if (!updatedAt) {
return `Last updated recently by ${userName}`;
}

        const d = new Date(updatedAt);

        if (isNaN(d.getTime())) {
return `Last updated recently by ${userName}`;
}

        const timeStr = d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
        const isToday = d.toDateString() === new Date().toDateString();
        const dateStr = isToday ? 'today' : d.toLocaleDateString([], { month: 'short', day: 'numeric' });

        return `Last updated ${dateStr} at ${timeStr} by ${userName}`;
    };

    return (
        <aside className="absolute inset-y-0 right-0 z-20 w-full sm:w-[330px] xl:static shrink-0 h-full flex flex-col bg-card border-l max-xl:shadow-xl overflow-hidden">
            {/* Panel Header */}
            <div className="h-16 px-4 flex items-center justify-between border-b border-slate-200 dark:border-slate-800 shrink-0">
                <div className="min-w-0 pr-2">
                    <h3 className="text-base font-semibold truncate">
                        Customer details
                    </h3>
                    <p className="text-2xs text-muted-foreground mt-0.5 truncate">
                        Saved to this contact
                    </p>
                </div>
                {onClose && (
                    <button
                        type="button"
                        onClick={onClose}
                        className="flex size-10 items-center justify-center rounded-lg text-muted-foreground hover:text-foreground hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors shrink-0"
                        aria-label="Close customer details"
                        title="Close panel"
                    >
                        <X className="size-5" />
                    </button>
                )}
            </div>

            {/* Scrollable Form Body */}
            <form
                id="crm-details-form"
                onSubmit={handleSave}
                className="flex-1 overflow-y-auto p-4 space-y-4 text-xs"
            >
                {/* Full Name */}
                <div className="space-y-1">
                    <label className="font-medium">
                        Full name
                    </label>
                    <input
                        type="text"
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="Customer Full Name"
                        className="w-full h-10 px-3 text-sm rounded-lg border border-input bg-card placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
                    />
                </div>

                {/* Phone Number */}
                <div className="space-y-1">
                    <label className="font-medium">
                        Phone number
                    </label>
                    <input
                        type="text"
                        value={phoneNumber}
                        onChange={(e) => setPhoneNumber(e.target.value)}
                        placeholder="+1 (555) 000-0000"
                        className="w-full h-10 px-3 text-sm rounded-lg border border-input bg-card placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
                    />
                </div>

                {/* Email Address */}
                <div className="space-y-1">
                    <label className="font-medium">
                        Email address
                    </label>
                    <input
                        type="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="customer@company.com"
                        className="w-full h-10 px-3 text-sm rounded-lg border border-input bg-card placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
                    />
                </div>

                {/* Company */}
                <div className="space-y-1">
                    <label className="font-medium">
                        Company
                    </label>
                    <input
                        type="text"
                        value={companyName}
                        onChange={(e) => setCompanyName(e.target.value)}
                        placeholder="Company Name"
                        className="w-full h-10 px-3 text-sm rounded-lg border border-input bg-card placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
                    />
                </div>

                {/* Industry */}
                <div className="space-y-1">
                    <label className="font-medium">
                        Industry
                    </label>
                    <input
                        type="text"
                        value={industry}
                        onChange={(e) => setIndustry(e.target.value)}
                        placeholder="e.g. Technology / Logistics"
                        className="w-full h-10 px-3 text-sm rounded-lg border border-input bg-card placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
                    />
                </div>

                {/* Lead stage */}
                <div className="space-y-1">
                    <label className="font-medium">
                        Lead stage
                    </label>
                    <div className="relative">
                        <select
                            aria-label="Lead stage"
                            value={leadStage}
                            onChange={(e) => setLeadStage(e.target.value)}
                            className="w-full h-10 px-3 text-sm rounded-lg border border-input bg-card focus:outline-none focus:ring-2 focus:ring-ring appearance-none cursor-pointer"
                        >
                            <option value="New Lead">New Lead</option>
                            <option value="Enterprise Lead (High Priority)">
                                Enterprise Lead (High Priority)
                            </option>
                            <option value="Qualified Opportunity">Qualified Opportunity</option>
                            <option value="Discovery Call Booked">Discovery Call Booked</option>
                            <option value="Contract Pending">Contract Pending</option>
                            <option value="Closed Won">Closed Won</option>
                        </select>
                        <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2.5 text-brand-700 dark:text-brand-400">
                            <svg className="w-3.5 h-3.5 fill-current" viewBox="0 0 20 20">
                                <path d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" />
                            </svg>
                        </div>
                    </div>
                </div>

                {/* Internal Conversation Notes Section */}
                <div className="pt-1 space-y-1">
                    <div className="flex flex-col">
                        <span className="font-semibold text-slate-800 dark:text-slate-200">
                            Notes
                        </span>
                        <span className="text-2xs text-muted-foreground">
                            Only your team sees these
                        </span>
                    </div>
                    <textarea
                        rows={4}
                        value={internalNotes}
                        onChange={(e) => setInternalNotes(e.target.value)}
                        placeholder="• Key conversation points & notes..."
                        className="w-full p-2.5 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950/60 text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring leading-relaxed transition-all text-sm"
                    />
                    <p className="text-2xs text-muted-foreground/80 italic">
                        {formatLastUpdated(contact.updated_at)}
                    </p>
                </div>
            </form>

            {/* Bottom Action Footer */}
            <div className="p-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] border-t border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/30 flex items-center justify-end gap-2 shrink-0">
                <button
                    type="button"
                    onClick={handleDiscard}
                    disabled={saving}
                    className="h-10 px-4 rounded-lg border border-slate-200 dark:border-slate-800 text-xs font-semibold text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800/60 transition-colors cursor-pointer"
                >
                    Discard
                </button>

                <button
                    type="button"
                    onClick={() => handleSave()}
                    disabled={saving}
                    className="bg-brand-600 hover:bg-brand-700 active:bg-brand-800 text-white text-xs font-semibold h-10 px-4 rounded-lg transition-all cursor-pointer disabled:opacity-50"
                >
                    {saving ? 'Saving...' : 'Save changes'}
                </button>
            </div>
        </aside>
    );
}
