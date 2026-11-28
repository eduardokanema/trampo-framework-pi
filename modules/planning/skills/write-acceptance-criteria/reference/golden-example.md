# Golden example: FULL acceptance criteria

> A made-up item that shows the FULL format on every rubric dimension. Use it to calibrate, not to copy.

---

## Item: Save a product to a wishlist

**Purpose**

**As a** signed-in shopper browsing the catalogue
**I want** to save a product to my wishlist from the product page
**So that** I can compare my favourites later without searching for them again

**Design:** <design link>

**Requirements:**

- A wishlist holds at most **100** products.
- An add or remove completes in **under 500 ms** at the API.
- Only **active** products can be saved; archived or removed products cannot.

---

**Scenario 1: Shopper saves an active product to an empty wishlist**

```gherkin
Scenario: Shopper saves an active product to an empty wishlist
  Given a signed-in shopper with an empty wishlist
  And an active product shown on the product page
  When the shopper taps the empty heart on that product
  Then the heart changes to its filled state
  And the message "Saved to your wishlist" is shown
  And the product id is stored against the shopper's wishlist record
```

**Scenario 2: Shopper removes a product already on the wishlist**

```gherkin
Scenario: Shopper removes a product already on the wishlist
  Given a signed-in shopper whose wishlist already holds the product shown
  When the shopper taps the filled heart on that product
  Then the heart changes to its empty state
  And the message "Removed from your wishlist" is shown
  And the product id is deleted from the shopper's wishlist record
```

**Scenario 3: Shopper reaches the wishlist limit**

```gherkin
Scenario: Shopper tries to save a product when the wishlist is full
  Given a signed-in shopper whose wishlist already holds 100 products
  When the shopper taps the empty heart on a new product
  Then the error "Your wishlist is full. Remove a product to add another." is shown
  And the heart stays empty
  And no product id is added to the shopper's wishlist record
```

**Scenario 4: Product becomes inactive before the save completes**

```gherkin
Scenario: Shopper saves a product that is no longer active
  Given a signed-in shopper viewing a product that has just been archived
  When the shopper taps the empty heart on that product
  Then the error "This product is no longer available." is shown
  And the heart stays empty
  And no product id is added to the shopper's wishlist record
  And a "product_inactive" outcome code is recorded against the attempt
```

---

**Notes:**

- Viewing the wishlist is a separate item; this one covers add and remove only.
- Open decision: whether a signed-out shopper who taps the heart is asked to sign in, or the heart is hidden.
  Signed-out behaviour is **out of scope** here and tracked separately.
- This item changes **behaviour** (state transitions, side effects, error handling), so its criteria are scenarios. A
  copy or styling change to the heart alone would be described as text with the design frame.
