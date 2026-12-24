/** What the privacy pages say about stored data. Keep it true: check the code before you change it. */
export const DATA_PROTECTION_FACTS = [
    {
        title: 'Channel tokens are encrypted by the application',
        text: 'Access tokens for WhatsApp, Instagram and Messenger are encrypted before they are saved. Message text, transcripts and contact details are not encrypted by the application: they rely on the disk encryption of the database server.',
    },
    {
        title: 'Each business sees only its own data',
        text: 'Conversations, contacts and documents belong to one workspace, and every search is limited to that workspace.',
    },
    {
        title: 'AI providers receive message text and voice notes',
        text: 'To answer, the system sends the message, recent conversation and matching passages of your documents to the AI provider set up by the operator (Google, Groq, xAI or OpenAI). Phone numbers, email addresses and CNIC numbers in text are masked first. Voice recordings are sent as they are. Whether a provider may use this content to improve its products depends on the account: on the free tier of the Gemini API, Google does; on the paid tier it does not.',
    },
    {
        title: 'Looking back at conversations',
        text: 'A business can ask for a report on its recent chats. The same AI provider then reads them, with phone numbers, email addresses and CNIC numbers masked, to group topics, collect open questions and score the replies of the AI and of its staff. Only admins of that business see the result.',
    },
    {
        title: 'Protected connections',
        text: 'Meta and the AI providers are reached over HTTPS, and every message from Meta must carry a valid signature.',
    },
    {
        title: 'How long data is kept',
        text: 'Raw data received from Meta is deleted after 90 days and voice recordings after 30 days; their transcripts stay in the conversation. Conversations and contacts are kept until the business deletes them.',
    },
];
