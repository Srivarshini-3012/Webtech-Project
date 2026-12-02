/* =========================================================
   ReCircle - script.js
   Client-side interactivity, DOM manipulation, validation,
   and Fetch API integration with Django backend.
   ========================================================= */

function getCsrfToken() {
  var input = document.querySelector('#csrf-form [name="csrfmiddlewaretoken"]') ||
              document.querySelector('[name="csrfmiddlewaretoken"]');
  return input ? input.value : '';
}

/* 1. Home page: Category preview banner */
function setupCategoryPreview() {
  var figures = document.querySelectorAll('.category-figure');
  var heroImg = document.getElementById('heroImg');
  var heroHeading = document.getElementById('heroHeading');
  var heroDesc = document.getElementById('heroDesc');

  if (!figures.length || !heroImg) return;

  figures.forEach(function (figure) {
    figure.addEventListener('click', function () {
      var category = figure.getAttribute('data-category');
      var img = figure.getAttribute('data-img');
      var desc = figure.getAttribute('data-desc');

      if (img) {
        heroImg.src = img;
        heroImg.alt = 'Preview of ' + category + ' listings';
      }
      if (heroHeading) {
        heroHeading.textContent = 'Explore ' + category + ' on ReCircle';
      }
      if (heroDesc && desc) {
        heroDesc.textContent = desc;
      }

      figures.forEach(function (item) {
        item.classList.remove('active-category');
      });
      figure.classList.add('active-category');
    });
  });
}

/* 2. Home page: Community Like toggle */
function setupLikeButton() {
  var likeBtn = document.getElementById('likeBtn');
  var likeCount = document.getElementById('likeCount');
  if (!likeBtn || !likeCount) return;

  var liked = false;
  likeBtn.addEventListener('click', function () {
    var current = parseInt(likeCount.textContent, 10) || 0;
    liked = !liked;
    likeCount.textContent = liked ? current + 1 : Math.max(0, current - 1);
    likeBtn.classList.toggle('liked', liked);
  });
}

/* 3. Home / Support page: FAQ accordion */
function setupFaqAccordion() {
  var toggles = document.querySelectorAll('.faq-toggle');
  if (!toggles.length) return;

  toggles.forEach(function (toggle) {
    toggle.addEventListener('click', function () {
      var answer = toggle.nextElementSibling;
      var icon = toggle.querySelector('.faq-icon');
      if (!answer) return;

      answer.classList.toggle('hidden');
      if (icon) {
        icon.textContent = answer.classList.contains('hidden') ? '+' : '-';
      }
    });
  });
}

/* 4. Home page: Newsletter validation */
function setupNewsletterForm() {
  var form = document.getElementById('newsletterForm');
  var emailInput = document.getElementById('subEmail');
  var message = document.getElementById('newsletterMsg');
  if (!form || !emailInput || !message) return;

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    var email = emailInput.value.trim();
    var pattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

    if (!pattern.test(email)) {
      message.textContent = 'Please enter a valid email address.';
      message.className = 'form-message error';
      emailInput.classList.add('input-error');
      return;
    }

    emailInput.classList.remove('input-error');
    message.textContent = 'Subscribed! Weekly community highlights will be sent to ' + email + '.';
    message.className = 'form-message success';
    form.reset();
  });
}

/* 5. Fetch API Wishlist toggle (Products, Product Detail, Buyer Dashboard) */
function setupWishlist() {
  var buttons = document.querySelectorAll('.wishlist-btn');
  if (!buttons.length) return;

  var wishlistList = document.getElementById('wishlistList');
  var wishlistCount = document.getElementById('wishlistCount');
  var wishlistEmpty = document.getElementById('wishlistEmpty');
  var csrfToken = getCsrfToken();

  function refreshWishlistCounter() {
    if (!wishlistList) return;
    var count = wishlistList.querySelectorAll('li').length;
    if (wishlistCount) wishlistCount.textContent = count;
    if (wishlistEmpty) wishlistEmpty.classList.toggle('hidden', count !== 0);
  }

  buttons.forEach(function (button) {
    button.addEventListener('click', function () {
      var url = button.getAttribute('data-url');
      var productId = button.getAttribute('data-product-id');
      var productName = button.getAttribute('data-product');
      var action = button.classList.contains('added') ? 'remove' : 'add';

      if (!url || !csrfToken) return;
      button.disabled = true;

      fetch(url, {
        method: 'POST',
        headers: {
          'X-CSRFToken': csrfToken,
          'Content-Type': 'application/x-www-form-urlencoded'
        },
        body: new URLSearchParams({ action: action })
      })
        .then(function (resp) {
          if (!resp.ok) throw new Error('Request failed');
          return resp.json();
        })
        .then(function (data) {
          if (!data.success) throw new Error(data.message || 'Wishlist error');

          if (data.added) {
            button.classList.add('added');
            button.textContent = 'Saved in Wishlist';

            if (wishlistList && !wishlistList.querySelector('li[data-product-id="' + productId + '"]')) {
              var li = document.createElement('li');
              li.setAttribute('data-product-id', productId);
              var link = document.createElement('a');
              link.href = '/products/' + productId + '/';
              link.textContent = productName;
              li.appendChild(link);
              wishlistList.appendChild(li);
            }
          } else {
            button.classList.remove('added');
            button.textContent = '+ Wishlist';

            if (wishlistList) {
              var existing = wishlistList.querySelector('li[data-product-id="' + productId + '"]');
              if (existing) existing.remove();
            }
          }
          refreshWishlistCounter();
        })
        .catch(function () {
          alert('Could not update wishlist. Please refresh and try again.');
        })
        .finally(function () {
          button.disabled = false;
        });
    });
  });

  refreshWishlistCounter();
}

/* 6. Sell / Edit Product Form: Service-fee preview, char count, courier toggle, JS validation */
function setupSellHelpers() {
  var priceInput = document.getElementById('id_price');
  var feePreview = document.getElementById('feePreview');

  if (priceInput && feePreview) {
    function updateFee() {
      var price = parseFloat(priceInput.value);
      if (isNaN(price) || price <= 0) {
        feePreview.classList.add('hidden');
        return;
      }
      var fee = price * 0.05;
      var net = price - fee;
      feePreview.textContent =
        'Platform fee (5%): ₹' + fee.toFixed(2) + ' — Estimated payout: ₹' + net.toFixed(2);
      feePreview.classList.remove('hidden');
    }
    priceInput.addEventListener('input', updateFee);
    updateFee();
  }

  var descInput = document.getElementById('id_description');
  var charCount = document.getElementById('charCount');
  if (descInput && charCount) {
    var maxLen = parseInt(descInput.getAttribute('maxlength'), 10) || 500;
    function updateChars() {
      var len = descInput.value.length;
      charCount.textContent = len + ' / ' + maxLen + ' characters';
      charCount.classList.toggle('limit-near', len > maxLen * 0.9);
    }
    descInput.addEventListener('input', updateChars);
    updateChars();
  }

  var courierGroup = document.getElementById('courierDetails');
  var deliveryChecks = document.querySelectorAll('input[name="delivery_options"]');
  if (courierGroup && deliveryChecks.length) {
    function toggleCourier() {
      var courierSelected = false;
      deliveryChecks.forEach(function (checkbox) {
        var labelText = checkbox.parentElement ? checkbox.parentElement.textContent.toLowerCase() : '';
        if (checkbox.checked && labelText.indexOf('courier') !== -1) {
          courierSelected = true;
        }
      });
      courierGroup.classList.toggle('hidden', !courierSelected);
    }
    deliveryChecks.forEach(function (cb) {
      cb.addEventListener('change', toggleCourier);
    });
    toggleCourier();
  }
}

/* 7. Client-side Form Validation (Sell / Contact / Booking) */
function setupClientFormValidation() {
  var sellForm = document.getElementById('sellForm');
  if (sellForm) {
    sellForm.addEventListener('submit', function (event) {
      var productName = document.getElementById('id_product_name');
      var price = document.getElementById('id_price');
      var desc = document.getElementById('id_description');
      var status = document.getElementById('formStatus');
      var errors = [];

      if (productName && productName.value.trim().length < 3) {
        errors.push('Product name must be at least 3 characters.');
        productName.classList.add('input-error');
      } else if (productName) {
        productName.classList.remove('input-error');
      }

      var priceVal = price ? parseFloat(price.value) : NaN;
      if (!price || isNaN(priceVal) || priceVal <= 0) {
        errors.push('Asking price must be greater than ₹0.');
        if (price) price.classList.add('input-error');
      } else {
        price.classList.remove('input-error');
      }

      if (desc && desc.value.trim().length < 10) {
        errors.push('Description should be at least 10 characters.');
        desc.classList.add('input-error');
      } else if (desc) {
        desc.classList.remove('input-error');
      }

      if (errors.length) {
        event.preventDefault();
        if (status) {
          status.textContent = errors[0];
          status.className = 'form-message error';
        }
      }
    });
  }

  var contactForm = document.getElementById('contactForm');
  if (contactForm) {
    contactForm.addEventListener('submit', function (event) {
      var email = document.getElementById('id_email');
      var msg = document.getElementById('id_message');
      var status = document.getElementById('contactFormStatus');
      var pattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

      if (email && !pattern.test(email.value.trim())) {
        event.preventDefault();
        email.classList.add('input-error');
        if (status) {
          status.textContent = 'Please enter a valid email address.';
          status.className = 'form-message error';
        }
        return;
      }
      if (msg && msg.value.trim().length < 10) {
        event.preventDefault();
        msg.classList.add('input-error');
        if (status) {
          status.textContent = 'Message must be at least 10 characters long.';
          status.className = 'form-message error';
        }
      }
    });
  }
}

/* 8. Fetch API Indian PIN Code Lookup Widget (Support Page) */
function setupPincodeWidget() {
  var btn = document.getElementById('checkPincodeBtn');
  var pinInput = document.getElementById('pincodeInput');
  var output = document.getElementById('pincodeApiOutput');
  if (!btn || !pinInput || !output) return;

  btn.addEventListener('click', function () {
    var code = pinInput.value.replace(/\D/g, '');
    if (code.length !== 6) {
      output.textContent = 'Please enter a valid 6-digit Indian PIN code.';
      output.className = 'form-message error';
      return;
    }

    var apiUrl = btn.getAttribute('data-api-url') + '?code=' + encodeURIComponent(code);
    btn.disabled = true;
    fetch(apiUrl)
      .then(function (resp) {
        return resp.json().then(function (data) {
          return { ok: resp.ok, data: data };
        });
      })
      .then(function (res) {
        if (!res.ok || !res.data.success) {
          throw new Error(res.data.message || 'PIN code lookup failed.');
        }
        var d = res.data;
        output.className = 'form-message success';
        output.textContent =
          'PIN ' + d.pincode + ' verified: ' + d.office + ', ' + d.district + ', ' + d.state +
          ' (' + d.provider + ')';
      })
      .catch(function (err) {
        output.className = 'form-message error';
        output.textContent = err.message || 'Unable to verify PIN code right now.';
      })
      .finally(function () {
        btn.disabled = false;
      });
  });
}

document.addEventListener('DOMContentLoaded', function () {
  setupCategoryPreview();
  setupLikeButton();
  setupFaqAccordion();
  setupNewsletterForm();
  setupWishlist();
  setupSellHelpers();
  setupClientFormValidation();
  setupPincodeWidget();
});
