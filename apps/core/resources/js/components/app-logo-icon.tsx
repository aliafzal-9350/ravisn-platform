import type { ImgHTMLAttributes } from 'react';
import { cn } from '@/lib/utils';

/** The R mark. `onDark` is the version for dark surfaces such as the menu. */
export default function AppLogoIcon({
    className,
    onDark = false,
    ...props
}: ImgHTMLAttributes<HTMLImageElement> & { onDark?: boolean }) {
    return (
        <img
            src={onDark ? '/logo-r-light.png' : '/logo-r.png'}
            alt="RAVISN"
            {...props}
            className={cn('h-8 w-auto object-contain', className)}
        />
    );
}
