import { configureStore } from '@reduxjs/toolkit'

import authReducer from './authSlice'
import syncReducer from './syncSlice'
import configReducer from './configSlice'
import dockerReducer from './dockerSlice'

export const store = configureStore({
  reducer: {
    auth: authReducer,
    sync: syncReducer,
    config: configReducer,
    docker: dockerReducer,
  },
})

export type RootState = ReturnType<typeof store.getState>
export type AppDispatch = typeof store.dispatch
