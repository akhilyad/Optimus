"""
Auto-apply module - uses Selenium to automatically apply to jobs.
Supports LinkedIn Easy Apply, Indeed Apply, and generic forms.
No API keys needed - uses browser automation.
"""
import time
import logging
import os
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException, ElementNotInteractableException
)

logger = logging.getLogger(__name__)

# Default delays (seconds)
SHORT_DELAY = 1
MEDIUM_DELAY = 2
LONG_DELAY = 3


def get_driver(headless=False):
    """Create and return a Selenium WebDriver instance."""
    try:
        # Try undetected-chromedriver first (better anti-bot bypass)
        import undetected_chromedriver as uc
        options = uc.ChromeOptions()
        if headless:
            options.add_argument('--headless=new')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--window-size=1920,1080')
        driver = uc.Chrome(options=options)
        logger.info("Using undetected-chromedriver")
        return driver
    except Exception as e:
        logger.warning(f"undetected-chromedriver failed: {e}, trying standard selenium")

    try:
        from selenium.webdriver.chrome.service import Service as ChromeService
        from webdriver_manager.chrome import ChromeDriverManager
        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument('--headless=new')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option('excludeSwitches', ['enable-automation'])
        options.add_experimental_option('useAutomationExtension', False)
        service = ChromeService(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        logger.info("Using standard ChromeDriver")
        return driver
    except Exception as e:
        logger.error(f"ChromeDriver initialization failed: {e}")
        raise


def wait_and_find(driver, selector, by=By.CSS_SELECTOR, timeout=10):
    """Wait for element and return it."""
    try:
        element = WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((by, selector))
        )
        return element
    except TimeoutException:
        return None


def safe_click(driver, element):
    """Safely click an element with fallbacks."""
    try:
        element.click()
        return True
    except Exception:
        try:
            driver.execute_script("arguments[0].click();", element)
            return True
        except Exception as e:
            logger.error(f"Click failed: {e}")
            return False


def safe_type(element, text, clear_first=True):
    """Safely type text into an element."""
    try:
        if clear_first:
            element.clear()
        element.send_keys(text)
        return True
    except Exception as e:
        logger.error(f"Type failed: {e}")
        return False


def fill_field_by_label(driver, label_text, value):
    """Find and fill a form field by its label text."""
    try:
        # Try to find input associated with label
        labels = driver.find_elements(By.XPATH, f"//label[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{label_text.lower()}')]")
        for label in labels:
            for_attr = label.get_attribute('for')
            if for_attr:
                input_el = driver.find_element(By.ID, for_attr)
                if input_el:
                    safe_type(input_el, value)
                    return True
        return False
    except Exception:
        return False


class LinkedInApply:
    """Automates LinkedIn Easy Apply."""

    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, 10)

    def apply(self, job_url, user_data, resume_path=None, cover_letter=''):
        """
        Apply to a LinkedIn job using Easy Apply.
        Returns: dict with success, message, method
        """
        result = {'success': False, 'message': '', 'method': 'linkedin_easy_apply'}

        try:
            logger.info(f"Navigating to LinkedIn job: {job_url}")
            self.driver.get(job_url)
            time.sleep(MEDIUM_DELAY)

            # Check if logged in
            if 'login' in self.driver.current_url or 'signin' in self.driver.current_url:
                result['message'] = 'LinkedIn login required. Please log in to LinkedIn in the browser first.'
                logger.warning("LinkedIn login required")
                return result

            # Find Easy Apply button
            easy_apply_btn = None
            selectors = [
                '.jobs-apply-button--top-card',
                '[data-control-name="jobdetails_topcard_inapply"]',
                'button[aria-label*="Easy Apply"]',
                '.artdeco-button--primary',
            ]
            for sel in selectors:
                try:
                    btn = self.driver.find_element(By.CSS_SELECTOR, sel)
                    if 'easy apply' in btn.text.lower() or 'apply' in btn.text.lower():
                        easy_apply_btn = btn
                        break
                except NoSuchElementException:
                    continue

            if not easy_apply_btn:
                result['message'] = 'Easy Apply button not found. This job may not support Easy Apply.'
                return result

            safe_click(self.driver, easy_apply_btn)
            time.sleep(MEDIUM_DELAY)

            # Handle multi-step application
            max_steps = 8
            for step in range(max_steps):
                logger.info(f"LinkedIn apply step {step + 1}")
                time.sleep(SHORT_DELAY)

                # Fill contact info if present
                self._fill_contact_info(user_data)

                # Upload resume if requested
                if resume_path and step == 0:
                    self._upload_resume(resume_path)

                # Fill cover letter if present
                if cover_letter:
                    self._fill_cover_letter(cover_letter)

                # Fill other common fields
                self._fill_common_fields(user_data)

                # Check for "Next" or "Submit" button
                if self._click_next_or_submit(step, max_steps):
                    if step == max_steps - 1:
                        result['success'] = True
                        result['message'] = 'Application submitted successfully!'
                        logger.info("LinkedIn application submitted")
                        return result
                else:
                    # Assume submitted if no more buttons
                    result['success'] = True
                    result['message'] = 'Application process completed'
                    return result

                # Check if modal closed (application submitted)
                if not self._is_modal_open():
                    result['success'] = True
                    result['message'] = 'Application submitted!'
                    return result

            result['message'] = 'Application flow completed (max steps reached)'
            result['success'] = True
            return result

        except Exception as e:
            result['message'] = f'Error during application: {str(e)}'
            logger.error(f"LinkedIn apply error: {e}", exc_info=True)
            return result

    def _fill_contact_info(self, user_data):
        """Fill contact information fields."""
        try:
            # Phone number
            phone_inputs = self.driver.find_elements(By.CSS_SELECTOR, 'input[id*="phoneNumber"], input[name*="phone"]')
            for inp in phone_inputs:
                if not inp.get_attribute('value') and user_data.get('phone'):
                    safe_type(inp, user_data['phone'])
        except Exception:
            pass

    def _upload_resume(self, resume_path):
        """Upload resume file."""
        try:
            file_inputs = self.driver.find_elements(By.CSS_SELECTOR, 'input[type="file"]')
            for inp in file_inputs:
                if os.path.exists(resume_path):
                    inp.send_keys(os.path.abspath(resume_path))
                    time.sleep(SHORT_DELAY)
                    break
        except Exception as e:
            logger.warning(f"Resume upload failed: {e}")

    def _fill_cover_letter(self, cover_letter):
        """Fill cover letter text area."""
        try:
            textareas = self.driver.find_elements(By.CSS_SELECTOR, 'textarea[id*="coverLetter"], textarea[name*="cover"]')
            for ta in textareas:
                if not ta.get_attribute('value'):
                    safe_type(ta, cover_letter[:2000])
                    break
        except Exception:
            pass

    def _fill_common_fields(self, user_data):
        """Fill common application form fields."""
        try:
            # Years of experience dropdowns/inputs
            exp_patterns = ['years', 'experience', 'exp']
            all_inputs = self.driver.find_elements(By.CSS_SELECTOR, 'input[type="text"], select')
            for el in all_inputs:
                label = ''
                try:
                    el_id = el.get_attribute('id')
                    if el_id:
                        labels = self.driver.find_elements(By.CSS_SELECTOR, f'label[for="{el_id}"]')
                        if labels:
                            label = labels[0].text.lower()
                except Exception:
                    pass

                if any(p in label for p in exp_patterns) and user_data.get('experience_years'):
                    tag = el.tag_name
                    if tag == 'select':
                        try:
                            sel = Select(el)
                            sel.select_by_index(min(user_data['experience_years'], len(sel.options) - 1))
                        except Exception:
                            pass
                    elif tag == 'input' and not el.get_attribute('value'):
                        safe_type(el, str(user_data.get('experience_years', '1')))
        except Exception:
            pass

    def _click_next_or_submit(self, current_step, max_steps):
        """Click Next or Submit button. Returns True if clicked."""
        try:
            # Look for submit/review button on last step
            submit_btns = self.driver.find_elements(By.CSS_SELECTOR,
                'button[aria-label*="Submit"], button[data-easy-apply-next-button], '
                'button.artdeco-button--primary')

            for btn in submit_btns:
                btn_text = btn.text.lower()
                if btn.is_displayed() and btn.is_enabled():
                    if 'submit' in btn_text or 'review' in btn_text or 'next' in btn_text or 'continue' in btn_text:
                        safe_click(self.driver, btn)
                        time.sleep(MEDIUM_DELAY)
                        return True
        except Exception:
            pass
        return False

    def _is_modal_open(self):
        """Check if the application modal is still open."""
        try:
            modal = self.driver.find_element(By.CSS_SELECTOR, '.jobs-easy-apply-modal, [role="dialog"]')
            return modal.is_displayed()
        except NoSuchElementException:
            return False


class IndeedApply:
    """Automates Indeed job applications."""

    def __init__(self, driver):
        self.driver = driver

    def apply(self, job_url, user_data, resume_path=None, cover_letter=''):
        """Apply to an Indeed job."""
        result = {'success': False, 'message': '', 'method': 'indeed'}

        try:
            logger.info(f"Navigating to Indeed job: {job_url}")
            self.driver.get(job_url)
            time.sleep(MEDIUM_DELAY)

            # Find Apply button
            apply_btn = None
            selectors = [
                '#indeedApplyButton',
                '.jobsearch-IndeedApplyButton-newDesign',
                'button[id*="apply"]',
                'a[id*="apply"]',
            ]
            for sel in selectors:
                try:
                    btn = self.driver.find_element(By.CSS_SELECTOR, sel)
                    if btn.is_displayed():
                        apply_btn = btn
                        break
                except NoSuchElementException:
                    continue

            if not apply_btn:
                result['message'] = 'Apply button not found'
                return result

            safe_click(self.driver, apply_btn)
            time.sleep(LONG_DELAY)

            # Handle the application form
            max_steps = 6
            for step in range(max_steps):
                time.sleep(SHORT_DELAY)
                self._fill_form_fields(user_data, resume_path, cover_letter)

                # Try to proceed
                continued = self._click_continue()
                if not continued:
                    result['success'] = True
                    result['message'] = 'Application submitted!'
                    break

            return result

        except Exception as e:
            result['message'] = f'Error: {str(e)}'
            logger.error(f"Indeed apply error: {e}")
            return result

    def _fill_form_fields(self, user_data, resume_path, cover_letter):
        """Fill common Indeed form fields."""
        try:
            # Name fields
            name_parts = user_data.get('full_name', '').split(' ', 1)
            for field_id, value in [
                ('input-firstName', name_parts[0] if name_parts else ''),
                ('input-lastName', name_parts[1] if len(name_parts) > 1 else ''),
                ('input-email', user_data.get('email', '')),
                ('input-phoneNumber', user_data.get('phone', '')),
            ]:
                try:
                    el = self.driver.find_element(By.ID, field_id)
                    if el and not el.get_attribute('value') and value:
                        safe_type(el, value)
                except NoSuchElementException:
                    pass

            # Resume upload
            if resume_path and os.path.exists(resume_path):
                try:
                    file_input = self.driver.find_element(By.CSS_SELECTOR, 'input[type="file"]')
                    file_input.send_keys(os.path.abspath(resume_path))
                    time.sleep(SHORT_DELAY)
                except NoSuchElementException:
                    pass

        except Exception as e:
            logger.warning(f"Field fill error: {e}")

    def _click_continue(self):
        """Click continue/next/submit button."""
        try:
            btns = self.driver.find_elements(By.CSS_SELECTOR, 'button[type="submit"], button.ia-continueButton')
            for btn in btns:
                if btn.is_displayed() and btn.is_enabled():
                    safe_click(self.driver, btn)
                    time.sleep(MEDIUM_DELAY)
                    return True
        except Exception:
            pass
        return False


class GenericApply:
    """Generic job application automation for non-LinkedIn/Indeed sites."""

    def __init__(self, driver):
        self.driver = driver

    def apply(self, job_url, user_data, resume_path=None, cover_letter=''):
        """Attempt to auto-fill a generic job application form."""
        result = {'success': False, 'message': '', 'method': 'generic'}

        try:
            self.driver.get(job_url)
            time.sleep(LONG_DELAY)

            filled_count = 0
            filled_count += self._fill_by_name_attr(user_data)
            filled_count += self._fill_by_placeholder(user_data)

            if resume_path and os.path.exists(resume_path):
                self._upload_resume(resume_path)

            result['message'] = f'Filled {filled_count} fields. Please review and submit manually.'
            result['success'] = filled_count > 0
            return result

        except Exception as e:
            result['message'] = f'Error: {str(e)}'
            return result

    def _fill_by_name_attr(self, user_data):
        """Fill fields based on name attribute patterns."""
        field_map = {
            'name': user_data.get('full_name', ''),
            'firstname': user_data.get('full_name', '').split()[0],
            'lastname': user_data.get('full_name', '').split()[-1] if len(user_data.get('full_name', '').split()) > 1 else '',
            'email': user_data.get('email', ''),
            'phone': user_data.get('phone', ''),
            'linkedin': user_data.get('linkedin_url', ''),
            'github': user_data.get('github_url', ''),
            'website': user_data.get('portfolio_url', ''),
        }
        filled = 0
        try:
            inputs = self.driver.find_elements(By.CSS_SELECTOR, 'input[type="text"], input[type="email"], input[type="tel"]')
            for inp in inputs:
                name = (inp.get_attribute('name') or '').lower()
                if name and not inp.get_attribute('value'):
                    for key, value in field_map.items():
                        if key in name and value:
                            safe_type(inp, value)
                            filled += 1
                            break
        except Exception:
            pass
        return filled

    def _fill_by_placeholder(self, user_data):
        """Fill fields based on placeholder text."""
        filled = 0
        try:
            inputs = self.driver.find_elements(By.CSS_SELECTOR, 'input[placeholder]')
            for inp in inputs:
                placeholder = (inp.get_attribute('placeholder') or '').lower()
                if not inp.get_attribute('value'):
                    if 'email' in placeholder and user_data.get('email'):
                        safe_type(inp, user_data['email'])
                        filled += 1
                    elif 'phone' in placeholder and user_data.get('phone'):
                        safe_type(inp, user_data['phone'])
                        filled += 1
                    elif 'name' in placeholder and user_data.get('full_name'):
                        safe_type(inp, user_data['full_name'])
                        filled += 1
        except Exception:
            pass
        return filled

    def _upload_resume(self, resume_path):
        """Upload resume to file input."""
        try:
            file_inputs = self.driver.find_elements(By.CSS_SELECTOR, 'input[type="file"]')
            for inp in file_inputs:
                inp.send_keys(os.path.abspath(resume_path))
                time.sleep(SHORT_DELAY)
                break
        except Exception:
            pass


def auto_apply(job_url, user_data, resume_path=None, cover_letter='', headless=False, source=''):
    """
    Main auto-apply function. Detects job source and uses appropriate strategy.

    Args:
        job_url: URL of the job posting
        user_data: dict with user profile info
        resume_path: path to resume file
        cover_letter: cover letter text
        headless: run browser headlessly
        source: job source hint (linkedin, indeed, etc.)

    Returns:
        dict with success, message, method
    """
    driver = None
    try:
        driver = get_driver(headless=headless)

        url_lower = job_url.lower()

        if 'linkedin.com' in url_lower or source == 'linkedin':
            applier = LinkedInApply(driver)
        elif 'indeed.com' in url_lower or source == 'indeed':
            applier = IndeedApply(driver)
        else:
            applier = GenericApply(driver)

        result = applier.apply(job_url, user_data, resume_path, cover_letter)
        return result

    except Exception as e:
        logger.error(f"Auto-apply error: {e}", exc_info=True)
        return {'success': False, 'message': f'Failed to initialize browser: {str(e)}', 'method': 'unknown'}
    finally:
        if driver:
            try:
                time.sleep(2)
                driver.quit()
            except Exception:
                pass
