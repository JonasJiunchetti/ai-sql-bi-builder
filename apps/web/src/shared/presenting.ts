import { createContext, type Dispatch, type SetStateAction, useContext } from 'react';

/** Whether a dashboard is being presented (F019). The layout hides its header and width limit. */
export const PresentingContext = createContext<
  [presenting: boolean, set: Dispatch<SetStateAction<boolean>>]
>([false, () => undefined]);

export const usePresenting = () => useContext(PresentingContext);
