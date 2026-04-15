import { configureStore } from '@reduxjs/toolkit'

import authReducer from './authSlice'
import syncReducer from './syncSlice'
import configReducer from './configSlice'

export const store = configureStore({
  reducer: {
    auth: authReducer,
    sync: syncReducer,
    config: configReducer,
  },
})

export type RootState = ReturnType<typeof store.getState>
export type AppDispatch = typeof store.dispatch
