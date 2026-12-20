# SPDX-License-Identifier: Apache-2.0
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select, WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


class ManagementPage:
    def __init__(self, browser):
        self._browser = browser
        self._wait = WebDriverWait(browser, 15)

    def open(self, url, key):
        self._browser.get(f'{url}/#{key}')
        self.visible('dashboard')

    def visible(self, id):
        return self._wait.until(EC.visibility_of_element_located((By.ID, id)))

    def click(self, id):
        self._wait.until(EC.element_to_be_clickable((By.ID, id))).click()

    def fill(self, id, value):
        element = self.visible(id)
        element.clear()
        element.send_keys(str(value))

    def provision(self, zone, token, deviceID, port, startGateway, success=True):
        self.fill('provider-zone', zone)
        self.fill('provider-apiToken', token)
        self.fill('provider-deviceID', deviceID)

        if self._browser.find_element(By.ID, 'gatewayOptions').is_displayed():
            self.fill('gatewayPort', port)

        checkbox = self.visible('startAfterProvision')
        if checkbox.is_selected() != startGateway:
            checkbox.click()

        self.click('provisionTunnel')
        if success:
            self.waitForText('notice', 'Tunnel and gateway configuration saved.')
            self.visible('configuredView')
        else:
            self._wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, '#notice.error')))

        self._wait.until(EC.element_to_be_clickable((By.ID, 'provisionTunnel')))

    def configure(self, publicURL, port):
        self.fill('publicURL', publicURL)
        self.fill('gatewayPort', port)
        self._wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, '#configurationForm button'))).click()
        self.visible('configuredView')

    def register(self, name, endpoint, secretFile=None, displayName=None):
        self.click('addService')
        self.fill('displayName', displayName if displayName is not None else name)
        if name:
            self.fill('serviceName', name)
        self.fill('endpoint', endpoint)
        if secretFile:
            self.fill('upstreamSecretFile', secretFile)

        self.click('saveService')
        self._wait.until(EC.invisibility_of_element_located((By.ID, 'registerPanel')))
        self.waitForText('services', displayName if displayName is not None else name)

    def _serviceCard(self, name):
        return self._wait.until(EC.visibility_of_element_located(
            (By.XPATH, f"//article[.//span[@class='serviceName' and text()='{name}']]")))

    def serviceAction(self, name, label, confirm=False):
        self._serviceCard(name).find_element(By.XPATH, f"./div[@class='actions']/button[text()='{label}']").click()
        if confirm:
            self.confirm()

    def publishPath(self, name, path, upstreamPath, requestsPerMinute):
        self.serviceAction(name, 'Publish API path')
        self.fill('routePath', path)
        self.fill('routeUpstreamPath', upstreamPath)
        self.fill('routeRequestsPerMinute', requestsPerMinute)

        self.click('saveRoute')
        self._wait.until(EC.invisibility_of_element_located((By.ID, 'routePanel')))

    def routeAction(self, name, path, label, confirm=False):
        route = self._serviceCard(name).find_element(By.CSS_SELECTOR, f".route[data-path='{path}']")
        route.find_element(By.XPATH, f".//button[text()='{label}']").click()
        if confirm:
            self.confirm()

    def confirm(self):
        self._wait.until(EC.alert_is_present()).accept()

    def updateEndpoint(self, name, endpoint):
        self.serviceAction(name, 'Edit')
        self.fill('endpoint', endpoint)
        self.click('saveService')
        self.waitForText('services', endpoint)

    def renameService(self, name, displayName):
        self.serviceAction(name, 'Edit')
        self.fill('displayName', displayName)
        self.click('saveService')
        self._wait.until(EC.invisibility_of_element_located((By.ID, 'registerPanel')))
        self.waitForText('services', displayName)

    def _clipboardText(self):
        return self._browser.execute_async_script(
            'const done = arguments[0]; navigator.clipboard.readText().then(done, () => done(null));')

    def issuedConnection(self):
        origin = self._browser.current_url.split('/', 3)[:3]
        self._browser.execute_cdp_cmd('Browser.grantPermissions',
                                     {'origin': '/'.join(origin),
                                      'permissions': ['clipboardReadWrite', 'clipboardSanitizedWrite']})
        self._browser.execute_cdp_cmd('Page.bringToFront', {})
        values = {'url': self.visible('issuedURL').get_attribute('value'),
                  'token': self.visible('issuedToken').get_attribute('value')}
        buttons = {'url': 'copyIssuedURL', 'token': 'copyToken', 'key': 'copyHeaderKey',
                   'value': 'copyHeaderValue', 'header': 'copyHeader'}
        for key, button in buttons.items():
            self._browser.execute_async_script(
                'const done = arguments[0]; navigator.clipboard.writeText("").then(() => done(true), () => done(false));')
            self.click(button)
            values[key] = self._wait.until(lambda browser: self._clipboardText())

        return values

    @property
    def issuedFieldCount(self):
        return len(self.visible('tokenPanel').find_elements(By.CSS_SELECTOR, 'input'))

    def issueToken(self, name):
        self.serviceAction(name, 'Issue token', confirm=True)
        return self.visible('issuedToken').get_attribute('value')

    def waitForText(self, id, content):
        self._wait.until(lambda browser: content in self.visible(id).text)

    @property
    def language(self):
        return self._browser.find_element(By.TAG_NAME, 'html').get_attribute('lang')

    def selectLanguage(self, language):
        Select(self.visible('languageSelect')).select_by_value(language)
        self._wait.until(lambda browser: self.language == language)

    def reload(self):
        self._browser.refresh()
        self.visible('dashboard')

    def refresh(self):
        self.click('refresh')
