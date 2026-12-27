import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import {
  getCart, setCartItemQuantity, removeCartItem, clearCart,
  applyCoupon as postCoupon, removeCoupon as deleteCoupon,
} from '../services/cartService'
import { useAuth } from './AuthContext'

const CartContext = createContext(null)

const EMPTY_CART = {
  items: [], restaurant_subtotals: [], items_subtotal: '0',
  delivery_fee: '0', grand_total: '0', item_count: 0,
}

export function CartProvider({ children }) {
  const { token } = useAuth()
  const [cart, setCart] = useState(EMPTY_CART)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const refresh = useCallback(async () => {
    if (!token) { setCart(EMPTY_CART); return }
    setLoading(true); setError('')
    try {
      setCart(await getCart())
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => { refresh() }, [refresh])

  const applyCart = useCallback((payload) => {
    if (payload) setCart(payload)
  }, [])

  const changeQuantity = useCallback(async (itemId, quantity) => {
    try {
      applyCart(await setCartItemQuantity(itemId, quantity))
      return true
    } catch (e) {
      setError(e.message)
      return false
    }
  }, [applyCart])

  const removeItem = useCallback(async (itemId) => {
    try {
      applyCart(await removeCartItem(itemId))
      return true
    } catch (e) {
      setError(e.message)
      return false
    }
  }, [applyCart])

  const clear = useCallback(async () => {
    try {
      applyCart(await clearCart())
      return true
    } catch (e) {
      setError(e.message)
      return false
    }
  }, [applyCart])

  // these throw, so the coupon box can show why
  const applyCoupon = useCallback(async (code) => {
    applyCart(await postCoupon(code.trim()))
  }, [applyCart])

  const removeCoupon = useCallback(async () => {
    applyCart(await deleteCoupon())
  }, [applyCart])

  return (
    <CartContext.Provider
      value={{ cart, loading, error, refresh, changeQuantity, removeItem, clear, applyCoupon, removeCoupon }}
    >
      {children}
    </CartContext.Provider>
  )
}

export function useCart() {
  return useContext(CartContext)
}
