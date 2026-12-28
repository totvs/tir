import re
import time
import pandas as pd
import inspect
import os
import random
import uuid
import glob
import shutil
import cv2
import socket
import pathlib
import sys
import tir.technologies.core.enumerations as enum
import configparser
from functools import reduce
from selenium.webdriver.common.keys import Keys
from bs4 import BeautifulSoup, Tag
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import Select
from tir.technologies.core import base
from tir.technologies.core.log import Log, nump
from tir.technologies.core.config import ConfigLoader
from tir.technologies.core.language import LanguagePack
from tir.technologies.core.third_party.xpath_soup import xpath_soup
from tir.technologies.core.psutil_info import system_info
from tir.technologies.core.base import Base
from tir.technologies.core.numexec import NumExec
from math import sqrt, pow
from selenium.common.exceptions import *
from datetime import datetime
from tir.technologies.core.logging_config import logger
from io import StringIO
from tir.technologies.core.base_database import BaseDatabase

def count_time(func):
    """
    Decorator to count the time spent in a function.
    """
    def wrapper(*args, **kwargs):
        starttime = time.time()
        result = func(*args, **kwargs)
        endtime = time.time()
        logger().debug(f"Time spent in {func.__name__}: {endtime - starttime}")
        return result
    return wrapper

class WebappInternal(Base):
    """
    Internal implementation of Protheus Webapp class.

    This class contains all the methods defined to run Selenium Interface Tests on Protheus Webapp.

    Internal methods should have the **[Internal]** tag and should not be accessible to the user.

    :param config_path: The path to the config file. - **Default:** "" (empty string)
    :type config_path: str
    :param autostart: Sets whether TIR should open browser and execute from the start. - **Default:** True
    :type autostart: bool

    Usage:

    >>> # Inside __init__ method in Webapp class of main.py
    >>> def __init__(self, config_path="", autostart=True):
    >>>     self.__webapp = WebappInternal(config_path, autostart)
    """

    def __init__(self, config_path="", autostart=True):
        """
        [Internal]

        Initializes the WebappInternal instance and defines global variables.

        :ivar base_container: Layer element selector used on all methods.
        :ivar grid_check: List with fields from a grid that must be checked in the next LoadGrid call.
        :ivar grid_counters: Global counter of grids' last row to be filled.
        :ivar grid_input: List with fields from a grid that must be filled in the next LoadGrid call.
        :ivar used_ids: Dictionary of element ids and containers already captured by a label search.
        """
        webdriver_exception = None

        try:
            super().__init__(config_path, autostart)
        except WebDriverException as e:
            webdriver_exception = e

        self.containers_selectors = {
            "SetButton" : ".tmodaldialog,.ui-dialog, wa-dialog",
            "GetCurrentContainer": ".tmodaldialog, wa-dialog, wa-message-box",
            "AllContainers": "body,.tmodaldialog,.ui-dialog,wa-dialog",
            "ClickImage": "wa-dialog, .tmodaldialog",
            "BlockerContainers": ".tmodaldialog,.ui-dialog, wa-dialog",
            "Containers": ".tmodaldialog,.ui-dialog, wa-dialog"
        }

        self.grid_selectors = {
            "new_web_app": ".dict-tgetdados, .dict-tcbrowse, .dict-msbrgetdbase, .dict-tgrid, .dict-brgetddb, .dict-msselbr, .dict-twbrowse, .dict-tsbrowse"
        }

        self.grid_check = []
        self.grid_counters = {}
        self.grid_input = []
        self.down_loop_grid = False
        self.num_exec = NumExec()
        self.used_ids = {}
        self.tss = False
        self.blocker = None
        self.parameters = []
        self.procedures = []
        self.backup_parameters = []
        self.tree_base_element = ()
        self.tmenu_screen = None
        self.parameter_added = False
        self.parameters_set = False
        self.grid_memo_field = False
        self.range_multiplier = None
        self.test_suite = []
        self.current_test_suite = self.log.get_file_name('testsuite')
        self.restart_tss = False
        self.last_wa_tab_view_input_id = None
        self.mock_counter = 0
        self.mock_route = ''
        self.registry_endpoint = ''
        self.rac_endpoint = ''
        self.platform_endpoint = ''

        if not Base.errors:
            Base.errors = self.errors

        if not self.config.smart_test and self.config.issue:
            self.check_mot_exec()

        if webdriver_exception:
            message = f"Wasn't possible execute Start() method: {webdriver_exception}"
            self.restart_counter = 3
            self.log_error(message)
            self.assertTrue(False, message)

    def SetupTSS( self, initial_program = "", enviroment = ""):
        """
        Prepare the Protheus Webapp TSS for the test case, filling the needed information to access the environment.

        .. note::
            This method uses the user and password from config.json.

        :param initial_program: The initial program to load.
        :type initial_program: str
        :param enviroment: The initial environment to load.
        :type enviroment: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetupTSS("TSSMANAGER", "SPED")
        """

        self.config.poui_login = False

        self.restart_tss = True

        try:

            logger().info("Starting Setup TSS")
            self.tss = True
            self.service_process_bat_file()

            self.config.initial_program = initial_program
            enviroment = self.config.environment if self.config.environment else enviroment

            self.containers_selectors["SetButton"] = "body"
            self.containers_selectors["GetCurrentContainer"] = "wa-dialog, .tmodaldialog, body"

            if not self.config.skip_environment and not self.config.coverage:
                self.program_screen(initial_program, enviroment)

            if not self.log.program:
                self.log.program = self.get_program_name()

            if self.config.coverage:
                self.open_url_coverage(url=self.config.url, initial_program=initial_program, environment=self.config.environment)

            self.user_screen_tss()
            self.set_log_info_config() if self.config.log_info_config else self.set_log_info_tss()

            if self.config.num_exec:
                if not self.num_exec.post_exec(self.config.url_set_start_exec, 'ErrorSetIniExec'):
                    self.restart_counter = 3
                    self.log_error(f"WARNING: Couldn't possible send num_exec to server please check log.")

        except ValueError as e:
            self.log_error(str(e))
        except Exception as e:
            logger().exception(str(e))

    def user_screen_tss(self):
        """
        [Internal]

        Fills the TSS user login screen of Protheus with the user and password located on config.json.

        Usage:

        >>> # Calling the method
        >>> self.user_screen_tss()
        """
        logger().info("Fill user Screen")
        self.wait_element(term="[name='cUser']", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")

        self.SetValue('cUser', self.config.user, name_attr = True)
        self.SetValue('cPass', self.config.password, name_attr = True)
        self.SetButton("Entrar")

    def Setup(self, initial_program, date='', group='99', branch='01', module='', save_input=True):
        """
        Prepare the Protheus Webapp for the test case, filling the needed information to access the environment.

        :param initial_program: The initial program to load.
        :type initial_program: str
        :param date: The date to fill on the environment screen. - **Default:** "" (empty string)
        :type date: str
        :param group: The group to fill on the environment screen. - **Default:** "99"
        :type group: str
        :param branch: The branch to fill on the environment screen. - **Default:** "01"
        :type branch: str
        :param module: The module to fill on the environment screen. - **Default:** "" (empty string)
        :type module: str
        :param save_input: Boolean if all input info should be saved for later usage. Leave this flag 'True' if you are not sure. **Default:** True
        :type save_input: bool

        Usage:

        >>> # Calling the method:
        >>> oHelper.Setup("SIGAFAT", "18/08/2018", "T1", "D MG 01 ")
        """

        if self.config.smart_test or self.config.debug_log:
            logger().info(f"***System Info*** in Setup():")
            system_info()

        if 'POUILogin' in self.config.json_data and self.config.json_data['POUILogin'] == True:
            self.config.poui_login = True
        else:
            self.config.poui_login = False

        try:
            self.service_process_bat_file()

            if not initial_program:
                self.log_error("Couldn't find The initial program")

            if self.config.smart_erp:
                self.wait_smart_erp_environment()

            if not self.log.program:
                self.log.program = self.get_program_name()

            server_environment = self.config.environment

            if save_input:
                self.config.initial_program = initial_program
                self.config.date = self.date_format(date)
                self.config.group = group
                self.config.branch = branch
                self.config.module = module

            if self.config.coverage:
                self.open_url_coverage(url=self.config.url, initial_program=initial_program,
                                       environment=server_environment)

            if not self.config.valid_language:
                self.config.language = self.get_language()
                self.language = LanguagePack(self.config.language)

           
            if not self.config.skip_environment and not self.config.coverage:
                self.program_screen(initial_program=initial_program, environment=server_environment, poui=self.config.poui_login)

            self.log.webapp_version = self.driver.execute_script(
                        "return (typeof app !== 'undefined' && app && app.VERSION)"
                        " ? app.VERSION"
                        " : ((typeof window !== 'undefined' && typeof window.getApplicationVersion === 'function')"
                        " ? window.getApplicationVersion()"
                        " : null)"
                    )

            if not self.config.sso_login:    
                self.user_screen(True) if initial_program.lower() == "sigacfg" else self.user_screen()

                endtime = time.time() + self.config.time_out
                if not self.config.poui_login:
                    if self.webapp_shadowroot():
                        while (time.time() < endtime and (
                        not self.element_exists(term=self.language.database, scrap_type=enum.ScrapType.MIXED,
                                                main_container="body", optional_term='wa-text-view'))):
                            self.update_password()
                    else:
                        while (time.time() < endtime and (
                        not self.element_exists(term=self.language.database, scrap_type=enum.ScrapType.MIXED,
                                                main_container=".twindow", optional_term=".tsay"))):
                            self.update_password()

            self.environment_screen()

            self.close_screen_before_menu()

            if save_input:
                if self.config.log_info_config:
                    self.set_log_info_config() 
                else:
                    from tir.technologies.core.events import emit
                    emit('route.set_log_info')

            self.log.country = self.config.country
            self.log.execution_id = self.config.execution_id
            self.log.issue = self.config.issue

        except ValueError as error:
            self.log_error(error)
        except Exception as e:
            logger().exception(str(e))

        if self.config.num_exec:
            if not self.num_exec.post_exec(self.config.url_set_start_exec, 'ErrorSetIniExec'):
                self.restart_counter = 3
                self.log_error(f"WARNING: Couldn't possible send num_exec to server please check log.")

    def date_format(self, date):
        """
        [Internal]

        Formats a date string to match the configured data delimiter.
        Supports formats dd/mm/yyyy and dd/mm/yy.

        :param date: The date string to be formatted.
        :type date: str

        :return: The formatted date string using the configured delimiter.
        :rtype: str
        """
        pattern_1 = r'([\d]{2}).?([\d]{2}).?([\d]{4})'
        pattern_2 = r'([\d]{2}).?([\d]{2}).?([\d]{2})'

        d = self.config.data_delimiter

        formatted_date = re.sub(pattern_1, rf'\1{d}\2{d}\3', date)

        if not re.match(pattern_1, formatted_date):
            formatted_date = re.sub(pattern_2, rf'\1{d}\2{d}\3', date)

        return formatted_date

    def merge_date_mask(self, base_date, date):
        """
        [Internal]

        Merges a date string with a base date format mask.
        If the base_date uses a 4-digit year format (dd/mm/yyyy), returns date as-is.
        If it uses a 2-digit year format (dd/mm/yy), truncates the year to 2 digits.

        :param base_date: Reference date string used to determine the year format.
        :type base_date: str
        :param date: The full date string (dd/mm/yyyy) to be merged.
        :type date: str

        :return: The date string adjusted to match the format of base_date.
        :rtype: str
        """
        d = self.config.data_delimiter

        pattern_1 = (r"\d{2}*\d{2}*\d{4}").replace("*", d)
        pattern_2 = (r"\d{2}*\d{2}*\d{2}").replace("*", d)

        match1 = re.match(pattern_1, base_date)
        match2 = re.match(pattern_2, base_date)


        if match1:
            return date
        elif match2:
            split_date = date.split(d)
            return f"{split_date[0]}{d}{split_date[1]}{d}{split_date[-1][-2:]}"

    def close_screen_before_menu(self):
        """
        [Internal]

        Closes any open screens (warning, coin, modal) before navigating the lateral menu.
        Waits until the main menu or home screen element is visible.
        """

        if self.config.new_home:
            term = "[class*='card-wrapper']"
            twebview = True
        else:
            term = '.dict-tmenu'
            twebview = False

        endtime = time.time() + self.config.time_out
        while (time.time() < endtime and (
                not self.element_exists(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body", twebview=twebview))):
            self.close_warning_screen()
            self.close_coin_screen()
            self.close_modal()

    def service_process_bat_file(self):
        """
        [Internal]
        This method creates a batfile in the root path to kill the process and its children.
        """
        if self.config.smart_test:
            if sys.platform == 'win32':
                with open("firefox_task_kill.bat", "w", ) as firefox_task_kill:
                    firefox_task_kill.write(f"taskkill /f /PID {self.driver.service.process.pid} /T")

    def program_screen(self, initial_program="", environment="", poui=False):
        """
        [Internal]

        Fills the first screen of Protheus with the first program to run and the environment to connect.

        :param initial_program: The initial program to load
        :type initial_program: str
        :param environment: The environment to connect
        :type environment: str

        Usage:

        >>> # Calling the method
        >>> self.program_screen("SIGAADV", "MYENVIRONMENT")
        """

        program_screen = []

        if not environment:
            environment = self.config.environment

        if self.config.coverage:
            self.open_url_coverage(url=self.config.url, initial_program=initial_program,
                                   environment=environment)

        self.config.poui_login = poui
        endtime = time.time() + 10

        while time.time() < endtime and not program_screen:
            start_program_term = '#selectStartProg'
            program_screen = self.web_scrap(term=start_program_term, scrap_type=enum.ScrapType.CSS_SELECTOR,
                                    main_container='body',
                                    check_help=False, check_error=False)


        if program_screen:
            self.filling_initial_program(initial_program)
            self.filling_server_environment(environment)

            if self.webapp_shadowroot():
                self.wait_until_to(expected_condition = "element_to_be_clickable", element=".startParameters", locator = By.CSS_SELECTOR)
                parameters_screen = self.driver.find_element(By.CSS_SELECTOR, ".startParameters")
                buttons = self.execute_js_selector('wa-button', parameters_screen)
                button = next(iter(list(filter(lambda x: 'ok' in x.text.lower().strip(), buttons))), None)
            else:
                button = self.driver.find_element(By.CSS_SELECTOR, ".button-ok")

            self.click(button)

    def filling_initial_program(self, initial_program):
        """
        [Internal]

        Fills the initial program field on the program selection screen.

        :param initial_program: The initial program name to be selected.
        :type initial_program: str
        """

        if self.webapp_shadowroot():
            start_program = '#selectStartProg'
        else:
            start_program = '#inputStartProg'

        logger().info(f'Filling Initial Program: "{initial_program}"')

        self.fill_select_element(term=start_program, user_value=initial_program)
        
    def filling_server_environment(self, environment):
        """
        [Internal]

        Fills the server environment field on the program selection screen.

        :param environment: The server environment name to be selected.
        :type environment: str
        """

        if self.webapp_shadowroot():
            input_environment = '#selectEnv'
        else:
            input_environment = '#inputEnv'

        logger().info(f'Filling Server Environment: "{environment}"')

        self.fill_select_element(term=input_environment, user_value=environment)
       
    def fill_select_element(self, term, user_value):
        """
        [Internal]

        Finds and fills a select/input element identified by a CSS selector with the given value.
        Retries until the value matches or the timeout is reached.

        :param term: CSS selector of the element to fill.
        :type term: str
        :param user_value: The value to be entered into the element.
        :type user_value: str
        """

        element_value = ''
        try_counter = 0	

        endtime = time.time() + self.config.time_out
        while (time.time() < endtime and (element_value != user_value.strip())):

            soup = self.get_current_DOM()

            soup_element = next(iter(soup.select(term)), None)
            if soup_element is None:
                self.restart_counter += 1
                message = f"Couldn't find '{term}' element."
                self.log_error(message)
                raise ValueError(message)

            element = lambda: self.soup_to_selenium(soup_element)

            self.set_element_focus(element())
            self.click(element())
            self.try_send_keys(element, user_value, try_counter)
            try_counter += 1

            if try_counter > 4:
                try_counter = 0
            
            if self.webapp_shadowroot():
                element_value = self.get_web_value(next(iter(self.execute_js_selector('input', element())))).strip() if self.execute_js_selector('input', element()) else None
            else:
                element_value = self.get_web_value(element())

        if (element_value.strip() != user_value.strip()):
            self.restart_counter += 1
            message = f"Couldn't fill '{term}' element."
            self.log_error(message)
            raise ValueError(message)

    def user_screen(self, admin_user=False):
        """
        [Internal]

        Fills the user login screen of Protheus with the user and password located on config.json.

        :param admin_user: If True, uses ``user_cfg``/``password_cfg`` (or the smart_test
            admin credentials) instead of the default user/password. - **Default:** False
        :type admin_user: bool

        :raises ValueError: If the login screen is not found after the waits and reloads,
            if the user input element is not found/filled within the
            timeout, or if a non-empty password is configured but its input element
            is not found/filled within the timeout.

        Usage:

        >>> # Calling the method
        >>> self.user_screen()
        """

        logger().debug('Filling user screen')

        user_text = self.config.user_cfg if admin_user and self.config.user_cfg else self.config.user
        password_text = self.config.password_cfg if admin_user and self.config.password_cfg else self.config.password

        shadow_root = not self.config.poui_login

        if self.config.smart_test and admin_user and not self.config.user_cfg:
            user_text = "admin"
            password_text = "1234"

        if self.webapp_shadowroot(shadow_root=shadow_root):
            get_user = '[name=cGetUser]'
            get_password = '[name=cGetPsw]'
        else:
            get_user = "[name='cGetUser'] > input"
            get_password = "[name='cGetPsw'] > input"

        if self.config.poui_login:
            self.twebview_context = True

        # Wait for the login screen with decreasing timeouts, reloading after each miss.
        # A last short check after the final reload decides whether the screen is really missing.
        login_screen_found = False
        for login_timeout in (self.config.time_out, self.config.time_out / 2, self.config.time_out / 4):
            if self.wait_user_screen(login_timeout):
                login_screen_found = True
                break
            self.reload_user_screen()

        if not login_screen_found:
            login_screen_found = self.wait_user_screen(1)

        if not login_screen_found:
            self.restart_counter += 1
            message = "Couldn't find the login screen."
            self.log_error(message)
            raise ValueError(message)

        self.set_multilanguage()

        logger().info("Filling User")

        try_counter = 0
        user_value = ''
        user_element = None
        endtime = time.time() + self.config.time_out
        while (time.time() < endtime and (user_value.strip() != user_text.strip())):

            logger().debug("Looking for user element...")

            if self.config.poui_login:
                soup = self.get_current_DOM(twebview=True)
            else:
                soup = self.get_current_DOM()

            try:
                if self.config.poui_login:
                    user_element = next(iter(soup.select(".po-page-login-info-field .po-input")), None)
                else:
                    user_element = next(iter(soup.select(get_user)), None)

                if user_element is None:
                    time.sleep(1)
                    continue

            except AttributeError as e:
                self.log_error(str(e))
                raise AttributeError(e)

            if self.webapp_shadowroot():
                user = lambda: self.soup_to_selenium(user_element)
            else:
                if try_counter == 0:
                    user = lambda: self.soup_to_selenium(user_element)
                else:
                    user = lambda: self.soup_to_selenium(user_element.parent)

            logger().debug("Filling user element...")
            
            self.set_element_focus(user())
            self.wait_until_to(expected_condition="element_to_be_clickable", element=user_element, locator=By.XPATH,
                               timeout=True)
            self.double_click(user())
            self.send_keys(user(), user_text)
            self.send_keys(user(), Keys.ENTER)

            if self.webapp_shadowroot(shadow_root=shadow_root):
                user_value = self.get_web_value(
                    self.driver.execute_script("return arguments[0].shadowRoot.querySelector('input')", user()))
            else:
                user_value = self.get_web_value(user())

            if not user_value:
                user_value = ''

            try_counter += 1 if (try_counter < 1) else -1

        if (not user_element) or (user_value.strip() != user_text.strip()):
            self.restart_counter += 1
            message = "Couldn't fill User input element."
            self.log_error(message)
            raise ValueError(message)

        logger().info("Filling Password")
        
        try_counter = 0
        password_value = ''
        password_element = None
        endtime = time.time() + self.config.time_out
        while (time.time() < endtime and not password_value and self.config.password != ''):

            logger().debug("Looking for password element...")

            if self.config.poui_login:
                soup = self.get_current_DOM(twebview=True)
            else:
                soup = self.get_current_DOM()
            if self.config.poui_login:
                password_element = next(iter(soup.select(".po-input-icon-right")), None)
            else:
                password_element = next(iter(soup.select(get_password)), None)

            if password_element is None:
                time.sleep(0.5)
                continue

            if self.webapp_shadowroot():
                password = lambda: self.soup_to_selenium(password_element)
            else:
                if try_counter == 0:
                    password = lambda: self.soup_to_selenium(password_element)
                else:
                    password = lambda: self.soup_to_selenium(password_element.parent)

            logger().debug("Filling password element...")
            
            self.set_element_focus(password())
            self.wait_until_to(expected_condition="element_to_be_clickable", element=password_element, locator=By.XPATH,
                               timeout=True)
            self.click(password())
            self.send_keys(password(), Keys.HOME)
            self.send_keys(password(), password_text)

            if not self.config.poui_login:
                self.send_keys(password(), Keys.ENTER)
            else:
                self.send_keys(password(), Keys.TAB)

            password_value = self.get_web_value(password())

            if not password_value:
                password_value = ''

            self.wait_blocker()
            try_counter += 1 if (try_counter < 1) else -1

        if self.config.password != '' and ((not password_element) or not password_value):
            self.restart_counter += 1
            message = "Couldn't fill Password input element."
            self.log_error(message)
            raise ValueError(message)

        if self.webapp_shadowroot(shadow_root=shadow_root):
            wa_buttons = self.driver.execute_script(
                "return document.querySelectorAll('wa-button')")
            button_element = next(
                iter(list(filter(lambda x: self.language.enter.lower().strip() in x.text.lower().strip(), wa_buttons))),
                None)
        else:
            button_element = next(iter(list(filter(lambda x: self.language.enter in x.text, soup.select("button")))),
                                  None)

        if button_element is None:
            self.restart_counter += 1
            message = "Couldn't find Enter button."
            self.log_error(message)
            raise ValueError(message)

        if self.webapp_shadowroot(shadow_root=shadow_root):
            button = lambda: button_element
        else:
            button = lambda: self.soup_to_selenium(button_element, twebview=self.config.poui_login)

        if self.config.poui_login:
            self.switch_to_iframe()

        self.send_action(self.click, button)

    def reload_user_screen(self):
        """
        [Internal]

        Refresh the page - retry load user_screen

        This method only reloads the page. Waiting for the login screen after
        the reload is the caller's responsibility.
        """

        logger().debug('Reloading user screen')

        server_environment = self.config.environment

        self.restart_browser()

        if self.config.coverage:
            self.driver_get(url=f"{self.config.url}/?StartProg=CASIGAADV&A={self.config.initial_program}&Env={self.config.environment}")

        if not self.config.skip_environment and not self.config.coverage:
            self.program_screen(self.config.initial_program, environment=server_environment, poui=self.config.poui_login)


    def close_ballon_last_login(self):
        """
        [Internal]

        Closes the balloon notification about the last login, if present.
        """

        bs4_close_button = lambda: next(iter(self.get_current_DOM().select('[style*=ballon_close]')), None)

        if bs4_close_button():
            endtime = time.time() + self.config.time_out
            while time.time() < endtime and self.element_is_displayed(bs4_close_button()):
                button = self.soup_to_selenium(bs4_close_button())
                self.click(button)

    def environment_screen(self, change_env=False):
        """
        [Internal]

        Fills the environment screen of Protheus with the values passed on the Setup method.
        Used to fill the fields triggered by the ChangeEnvironment method as well.

        :param change_env: Boolean if the method is being called by ChangeEnvironment. - **Default:** False
        :type change_env: bool

        Usage:

        >>> # Calling the method
        >>> self.environment_screen()
        """

        if change_env:
            label = self.language.confirm
            container = "body"
        else:
            label = self.language.confirm_in_environment_screen
            container = ".twindow"

        shadow_root = not self.config.poui_login

        self.filling_date(shadow_root=shadow_root, container=container)

        self.filling_group(shadow_root=shadow_root, container=container)

        self.filling_branch(shadow_root=shadow_root, container=container)

        self.filling_environment(shadow_root=shadow_root, container=container)

        if self.config.poui_login:
            buttons = self.filter_displayed_elements(
                self.web_scrap(label, scrap_type=enum.ScrapType.MIXED, optional_term="button", main_container="body",
                               twebview=True),
                True, twebview=True)
        else:
            optional_term = "wa-button" if self.webapp_shadowroot(shadow_root=shadow_root) else "button"
            if self.webapp_shadowroot(shadow_root=shadow_root):
                buttons = self.web_scrap(term=f"[caption*={label}]", scrap_type=enum.ScrapType.CSS_SELECTOR,
                                         main_container='body', optional_term=optional_term)
            else:
                buttons = self.web_scrap(label, scrap_type=enum.ScrapType.MIXED, optional_term=optional_term, second_term='button', main_container="body")

            buttons = list(filter(lambda x: self.element_is_displayed(x), buttons ))

        if len(buttons) > 1:
            button_element = buttons.pop()
        else:
            button_element = next(iter(buttons), None) if buttons else None

        button = lambda: self.soup_to_selenium(button_element)

        if not change_env and not button:
            self.restart_counter += 1
            message = f"Couldn't find {label} button."
            self.log_error(message)
            raise ValueError(message)

        if self.config.poui_login:
            self.switch_to_iframe()

        click = 1
        if self.config.poui_login:
            num_of_trying = 0
            max_num_of_trying = 5

            self.switch_to_iframe()
            logger().info('Clicking on Button')

            self.wait_blocker()
            while max_num_of_trying >= num_of_trying:
                try:
                    self.click(button(), enum.ClickType(click))
                    time.sleep(1)
                except:
                    logger().info('Button click completed')
                    break
                num_of_trying += 1
        else:
            endtime = time.time() + self.config.time_out
            while time.time() < endtime and self.element_is_displayed(button()):
                logger().info('Clicking on Button')
                self.wait_blocker()
                self.click(button(), enum.ClickType(click))
                time.sleep(2)
                click += 1
                if click == 4:
                    click = 1

        if not self.config.poui_login:
            if self.webapp_shadowroot(shadow_root=shadow_root):
                self.wait_element_timeout(term=self.language.database, scrap_type=enum.ScrapType.MIXED, timeout = 120, optional_term='wa-text-view', main_container="body", presence=False)
            else:
                self.wait_element(term=self.language.database, scrap_type=enum.ScrapType.MIXED, presence=False,
                                  optional_term="input", main_container=container)
        else:
            self.driver.switch_to.default_content()
            self.config.poui_login = False

    def filling_date(self, shadow_root=None, container=None):
        """
        [Internal]

        Fills the date field on the environment screen with the date configured in config.json.
        If no date is configured, uses today's date. Retries until the value matches or the timeout is reached.

        :param shadow_root: Indicates whether to use shadow root selectors. - **Default:** None
        :type shadow_root: bool
        :param container: CSS selector of the container element. - **Default:** None
        :type container: str
        """
        d = self.config.data_delimiter
        if not self.config.date:
            self.config.date = datetime.today().strftime(f'%d{d}%m{d}%Y')

        click_type = 1
        send_type = 1
        base_date_value = ''
        group_bs = None
        datepicker_main = None

        endtime = time.time() + self.config.time_out / 2
        while (time.time() < endtime and (base_date_value.strip() != self.config.date.strip())):

            if self.config.poui_login:
                base_dates = self.web_scrap(term=".po-datepicker", main_container='body',
                                            scrap_type=enum.ScrapType.CSS_SELECTOR, twebview=True)
            else:
                if self.webapp_shadowroot(shadow_root=shadow_root):
                    base_dates = self.web_scrap(term="[name='dDataBase'], [name='__dInfoData']",
                                                scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                main_container='body',
                                                optional_term='wa-text-input')
                    if not group_bs:
                        group_bs = self.group_element(shadow_root, container)
                        if group_bs:
                            group_element = lambda: self.soup_to_selenium(group_bs)
                            group_value = self.get_web_value(group_element())
                else:
                    base_dates = self.web_scrap(term="[name='dDataBase'] input, [name='__dInfoData'] input",
                                                scrap_type=enum.ScrapType.CSS_SELECTOR, label=True,
                                                main_container=container)

            if base_dates:
                if len(base_dates) > 1:
                    base_date = base_dates.pop()
                else:
                    base_date = next(iter(base_dates), None)

                if base_date:
                    if self.webapp_shadowroot() and not self.config.poui_login:
                        date = lambda: next(iter(self.execute_js_selector('input', self.soup_to_selenium(base_date))),
                                            None)
                        datepicker_is_valid =lambda: True
                    else:
                        date = lambda: self.soup_to_selenium(base_date)
                        datepicker_main = base_date.find_parent('po-datepicker')
                        if datepicker_main:
                            datepicker_element = self.soup_to_selenium(datepicker_main)
                            datepicker_is_valid = lambda: self.poui_datepicker_is_valid(datepicker_element)

                    if self.config.poui_login:
                        self.switch_to_iframe()

                    logger().info(f'Filling Date: "{self.config.date}"')

                    self.wait_blocker()
                    for i in range(3):
                        self.click(date(), click_type=enum.ClickType(click_type))
                        ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(Keys.CONTROL).perform()
                        ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                            Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()

                        self.try_send_keys(date, self.config.date, try_counter=send_type)

                        base_date_value = self.merge_date_mask(self.config.date, self.get_web_value(date()))
                        if self.config.poui_login:
                            ActionChains(self.driver).send_keys(Keys.TAB * 2).perform()

                        time.sleep(1)
                        send_type += 1
                        if send_type > 3:
                            send_type = 1

                        if base_date_value.strip() == self.config.date.strip() and datepicker_is_valid():
                            break

                        if not self.is_active_element(date()) and click_type == 3:
                            self.filling_group(shadow_root, container, group_value)

                click_type += 1
                if click_type > 3:
                    click_type = 1


    def poui_datepicker_is_valid(self, datepicker):
        """

        :param datepicker: beautiful soup datepicker tag component
        :type datepicker: BeautifulSoup

        :return: True when valid else False
        """
        try:
            datepicker_class = datepicker.get_attribute("class").split()
            return "ng-valid" in datepicker_class
        except (AttributeError, TypeError) as e:
            logger().debug(f'Something wrong with Datepicker, please check it: {e}')
            return False


    def filling_group(self, shadow_root=None, container=None, group_value=''):
        """
        [Internal]

        Fills the group field on the environment screen with the value configured in config.json
        or with the provided group_value. Retries until the value matches or the timeout is reached.

        :param shadow_root: Indicates whether to use shadow root selectors. - **Default:** None
        :type shadow_root: bool
        :param container: CSS selector of the container element. - **Default:** None
        :type container: str
        :param group_value: The group value to fill. If empty, uses config.group. - **Default:** '' (empty string)
        :type group_value: str
        """

        click_type = 1
        group_current_value = ''
        if group_value:
            group_value = group_value
        else:
            group_value = self.config.group

        endtime = time.time() + self.config.time_out / 2
        while (time.time() < endtime and (group_current_value.strip() != group_value.strip())):

            group_element = self.group_element(shadow_root, container)

            if group_element:
                group = lambda: self.soup_to_selenium(group_element)

                if self.config.poui_login:
                    self.switch_to_iframe()

                logger().info(f'Filling Group: "{group_value}"')
                self.wait_blocker()
                self.click(group(), click_type=enum.ClickType(click_type))
                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(Keys.CONTROL).perform()
                ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                    Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()
                self.send_keys(group(), group_value)
                group_current_value = self.get_web_value(group())
                if self.config.poui_login:
                    ActionChains(self.driver).send_keys(Keys.TAB).perform()

                time.sleep(1)
                click_type += 1
                if click_type > 3:
                    click_type = 1

        if not self.config.group:
            poui_iframe = True if self.config.poui_login else False
            group_content =  self.get_web_value(self.soup_to_selenium(self.group_element(shadow_root, container), twebview=poui_iframe))
            if group_content:
                self.config.group = group_content
            else:
                self.log_error(f'Please, fill group parameter in Setup() method')

    def group_element(self, shadow_root, container):
        """
        [Internal]

        Returns the group input element from the environment screen.

        :param shadow_root: Indicates whether to use shadow root selectors.
        :type shadow_root: bool
        :param container: CSS selector of the container element.
        :type container: str

        :return: The group input BeautifulSoup element, or None if not found.
        :rtype: BeautifulSoup object or None
        """
        if self.config.poui_login:
            group_elements = self.web_scrap(term=self.language.group, main_container='body',
                                            scrap_type=enum.ScrapType.TEXT, twebview=True)

            if group_elements:
                group_element = next(iter(group_elements))
                group_element = group_element.find_parent('pro-company-lookup')
                return next(iter(group_element.select('input')), None)
        else:
            if self.webapp_shadowroot(shadow_root=shadow_root):
                group_elements = self.web_scrap(term="[name='cGroup'], [name='__cGroup']",
                                                scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                main_container='body',
                                                optional_term='wa-text-input')
            else:
                group_elements = self.web_scrap(term="[name='cGroup'] input, [name='__cGroup'] input",
                                                scrap_type=enum.ScrapType.CSS_SELECTOR, label=True,
                                                main_container=container)

            if group_elements:
                if len(group_elements) > 1:
                    return group_elements.pop()
                else:
                    return next(iter(group_elements), None)

    def filling_branch(self, shadow_root=None, container=None):
        """
        [Internal]

        Fills the branch field on the environment screen with the value configured in config.json.
        Retries until the value matches or the timeout is reached. When the branch field is not
        found, it keeps looking until the timeout (config.time_out / 2) and then returns without
        filling it, without raising an exception and without calling log_error.

        :param shadow_root: Indicates whether to use shadow root selectors. - **Default:** None
        :type shadow_root: bool
        :param container: CSS selector of the container element. - **Default:** None
        :type container: str
        :return: None. The method returns after the branch is filled or the timeout is reached.
        :rtype: None
        """

        click_type = 1
        branch_value = ''
        endtime = time.time() + self.config.time_out / 2
        while (time.time() < endtime and (branch_value.strip() != self.config.branch.strip())):
            # Reset on every pass so an element found in a previous pass is never reused.
            branch_element = None

            if self.config.poui_login:
                branch_elements = self.web_scrap(term=self.language.branch, main_container='body',
                                                 scrap_type=enum.ScrapType.TEXT, twebview=True)

                if branch_elements:
                    branch_element = next(iter(branch_elements))
                    branch_parent = branch_element.find_parent('pro-branch-lookup')
                    branch_element = next(iter(branch_parent.select('input')), None) if branch_parent is not None else None
            else:
                if self.webapp_shadowroot(shadow_root=shadow_root):
                    branch_elements = self.web_scrap(term="[name='cFil'], [name='__cFil']",
                                                     scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                     main_container='body',
                                                     optional_term='wa-text-input')
                else:
                    branch_elements = self.web_scrap(term="[name='cFil'] input, [name='__cFil'] input",
                                                     scrap_type=enum.ScrapType.CSS_SELECTOR, label=True,
                                                     main_container=container)

                if branch_elements:
                    if len(branch_elements) > 1:
                        branch_element = branch_elements.pop()
                    else:
                        branch_element = next(iter(branch_elements), None)

            if branch_element:
                branch = lambda: self.soup_to_selenium(branch_element)

                if self.config.poui_login:
                    self.switch_to_iframe()

                logger().info(f'Filling Branch: "{self.config.branch}"')
                self.wait_blocker()
                self.click(branch(), click_type=enum.ClickType(click_type))
                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(Keys.CONTROL).perform()
                ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                    Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()
                self.send_keys(branch(), self.config.branch)
                branch_value = self.get_web_value(branch())
                if self.config.poui_login:
                    ActionChains(self.driver).send_keys(Keys.TAB).perform()

                time.sleep(1)
                click_type += 1
                if click_type > 3:
                    click_type = 1
            else:
                time.sleep(1)

    def filling_environment(self, shadow_root=None, container=None):
        """
        [Internal]

        Fills the module/environment field on the environment screen with the value configured in config.json.
        Retries until the value matches or the timeout is reached. Skips filling if the field is disabled.

        When ``initial_program`` is ``sigaadv`` or ``sigmdi`` and the environment field is not present
        on the screen (e.g. Protheus release >= 2610 with the new home screen), the loop exits immediately
        to avoid running until timeout.

        :param shadow_root: Indicates whether to use shadow root selectors. - **Default:** None
        :type shadow_root: bool
        :param container: CSS selector of the container element. - **Default:** None
        :type container: str
        """

        click_type = 1
        env_value = ''
        environment_element = None
        enable = True
        endtime = time.time() + self.config.time_out / 2
        while (time.time() < endtime and env_value.strip() != self.config.module.strip() and enable):

            if self.config.poui_login:
                environment_elements = self.web_scrap(term=self.language.environment, main_container='body',
                                                      scrap_type=enum.ScrapType.TEXT, twebview=True)

                if environment_elements:
                    environment_element = next(iter(environment_elements))
                    environment_element = environment_element.find_parent('pro-system-module-lookup')
                    environment_element = next(iter(environment_element.select('input')), None)
                elif not environment_elements and (self.config.initial_program or '').lower().strip() in ['sigaadv', 'sigamdi']:
                    logger().debug('Skipping environment fill: initial_program is sigaadv or sigamdi and no environment field found (release >= 2610).')
                    enable = False
            else:
                if self.webapp_shadowroot(shadow_root=shadow_root):
                    environment_elements = self.web_scrap(term="[name='cAmb']", scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                          main_container='body',
                                                          optional_term='wa-text-input')
                else:
                    environment_elements = self.web_scrap(term="[name='cAmb'] input",
                                                          scrap_type=enum.ScrapType.CSS_SELECTOR, label=True,
                                                          main_container=container)

                if environment_elements:
                    if len(environment_elements) > 1:
                        environment_element = environment_elements.pop()
                    else:
                        environment_element = next(iter(environment_elements), None)

            if environment_element:
                env = lambda: self.soup_to_selenium(environment_element)

                if self.config.poui_login:
                    self.switch_to_iframe()
                    enable = env().is_enabled()
                else:
                    enable = ("disabled" not in environment_element.parent.attrs[
                        "class"] and env().is_enabled()) and not env().get_attribute('disabled')

                if enable:
                    if self.config.poui_login:
                        self.switch_to_iframe()

                    logger().info(f'Filling Environment: "{self.config.module}"')
                    self.wait_blocker()
                    self.click(env(), click_type=enum.ClickType(click_type))
                    ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(
                        Keys.CONTROL).perform()
                    ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                        Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()
                    self.send_keys(env(), self.config.module)
                    env_value = self.get_web_value(env())
                    if self.config.poui_login:
                        ActionChains(self.driver).send_keys(Keys.TAB).perform()
                    time.sleep(1)
                    self.close_warning_screen()

                    time.sleep(1)
                    click_type += 1
                    if click_type > 3:
                        click_type = 1

    def ChangeEnvironment(self, date="", group="", branch="", module=""):
        """
        Clicks on the change environment area of Protheus Webapp and
        fills the environment screen.

        :param date: The date to fill on the environment screen. - **Default:** "" (empty string)
        :type date: str
        :param group: The group to fill on the environment screen. - **Default:** "" (empty string)
        :type group: str
        :param branch: The branch to fill on the environment screen. - **Default:** "" (empty string)
        :type branch: str
        :param module: The module to fill on the environment screen. - **Default:** "" (empty string)
        :type module: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.ChangeEnvironment(date="13/11/2018", group="T1", branch="D MG 01 ")
        """
        if date:
            self.config.date = date
        if group:
            self.config.group = group
        if branch:
            self.config.branch = branch
        if module:
            self.config.module = module

        self.escape_to_main_menu()

        element = self.change_environment_element_home_screen()
        if element:
            if self.webapp_shadowroot():
                if type(element) == Tag:
                    element = self.soup_to_selenium(element)
                element.click()
            else:
                self.click(self.driver.find_element(By.XPATH, xpath_soup(element)))
            self.environment_screen(True)
        else:
            self.log_error("Change Environment method did not find the element to perform the click or the element was not visible on the screen.")

        self.wait_blocker()
        self.close_warning_screen()
        self.close_coin_screen()

    def change_environment_element_home_screen(self):
        """
        [Internal]

        This method waits for the element to perform ChangeEnvironment and returns a soup element.

        Usage:

        >>> # Calling the method:
        >>> self.change_environment_element_home_screen()
        """
        endtime = time.time() + self.config.time_out
        while time.time() < endtime:

            if self.webapp_shadowroot():
                selector="wa-button"
                class_selector=".dict-tbutton"
            else:
                selector="button"
                class_selector=".tpanel > .tpanel > .tbutton"

            if self.wait_element_timeout(term=self.language.change_environment, scrap_type=enum.ScrapType.MIXED, timeout = 1, optional_term=selector, main_container="body"):
                return next(iter(self.web_scrap(term=self.language.change_environment, scrap_type=enum.ScrapType.MIXED, optional_term=selector, main_container="body")), None)
            elif self.wait_element_timeout(term=class_selector, scrap_type=enum.ScrapType.CSS_SELECTOR, timeout = 1, main_container="body"):
                tbuttons = self.filter_displayed_elements(self.web_scrap(term=class_selector, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body"), True)
                if self.webapp_shadowroot():
                    element = next(iter(list(filter(lambda x: 'TOTVS' in x.get('caption'), tbuttons))), None)
                else:
                    element = next(iter(list(filter(lambda x: 'TOTVS' in x.text, tbuttons))), None)
                if element:
                    return element

        return False

    def ChangeUser(self, user, password, initial_program = "", date='', group='', branch='', module=""):
        """
        Change the user then init protheus on home page.

        :param user: The new user to log in with.
        :type user: str
        :param password: The new password to log in with.
        :type password: str
        :param initial_program: The initial program to load. - **Default:** "" (previous initial_program)
        :type initial_program: str
        :param date: The date to fill on the environment screen. - **Default:** "" (previous date)
        :type date: str
        :param group: The group to fill on the environment screen. - **Default:** "" (previous group)
        :type group: str
        :param branch: The branch to fill on the environment screen. - **Default:** "" (previous branch)
        :type branch: str
        :param module: The module to fill on the environment screen. - **Default:** "" (previous module)
        :type module: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.ChangeUser("userTest", "a", "SIGAFAT", "18/08/2018", "T1", "D MG 01 ")
        >>> #------------------------------------------------------------------------
        >>> # Calling the method:
        >>> oHelper.ChangeUser(user="user08", password="8" )
        >>> #------------------------------------------------------------------------
        """
        if not user and not password:
            self.log_error("You must enter a user and a password to use ChangeUser!")
            return

        initial_program = self.config.initial_program if (not initial_program and self.config.initial_program) else initial_program
        date = self.config.date if (not date and self.config.date) else date
        group = self.config.group if (not group and self.config.group) else group
        branch = self.config.branch if (not branch and self.config.branch) else branch
        module = self.config.module if (not module and self.config.module) else module

        self.config.user = user
        self.config.password = password

        self.driver.refresh()
        logger().info(f"Change to the user: {user}")
        self.Setup(initial_program, date, group, branch, module)


    def close_modal(self):
        """
        [Internal]

        This method closes the modal in the opening screen.

        Usage:

        >>> # Calling the method:
        >>> self.close_modal()
        """
        dialog_term = "wa-dialog" if self.webapp_shadowroot() else ".tmodaldialog"
        button_term = ".dict-tbrowsebutton" if self.webapp_shadowroot() else ".tbrowsebutton"
        soup = self.get_current_DOM()
        modals = self.zindex_sort(soup.select(dialog_term), True)
        if modals and self.element_exists(term=f"{dialog_term} {button_term}", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body", check_error = False):
            buttons = modals[0].select(button_term)
            if buttons:
                if self.webapp_shadowroot():
                    regex = r"(<[^>]*>)?"
                    close_button = list(filter(lambda x: x.get('caption') and re.sub(regex, '', x['caption']).strip() == self.language.close ,buttons))
                else:
                    close_button = list(filter(lambda x: x.text == self.language.close, buttons))
                close_button = next(iter(close_button),None)
                time.sleep(0.5)
                selenium_close_button = lambda: self.driver.find_element(By.XPATH, xpath_soup(close_button))
                if close_button:
                    try:
                        self.wait_until_to( expected_condition = "element_to_be_clickable", element = close_button , locator = By.XPATH)
                        self.click(selenium_close_button())
                    except:
                        pass
    
    def check_screen_element(self, term="", selector=None, scraptype=enum.ScrapType.MIXED, check_error=True, twebview=False):
        """
        [Internal]

        This method checks if the screen element is displayed.
        """

        element_exists = True if self.element_exists(term=term, scrap_type=scraptype, optional_term=selector, main_container="body", check_error=check_error, twebview=twebview) else False
        
        logger().debug(f'Checking screen element: "{term}": {element_exists}')

        return element_exists
    
    def coin_screen_selectors(self):
        """
        [Internal]

        This method returns the selectors for the coin screen.
        """
        return self.get_screen_selectors("coin")

    def warning_screen_selectors(self):
        """
        [Internal]

        This method returns the selectors for the warning screen.
        """
        return self.get_screen_selectors("warning")

    def news_screen_selectors(self):
        """
        [Internal]

        This method returns the selectors for the news screen.
        """
        return self.get_screen_selectors("news")
    
    def browse_screen_selectors(self):
        """
        [Internal]

        This method returns the selectors for the browse screen.
        """
        return self.get_screen_selectors("browse")

    def get_screen_selectors(self, screen_type):
        """
        [Internal]

        This method returns the selectors for different screens based on the screen type.
        """

        selectors = {
            "coin": {
                "shadowroot": "wa-dialog > wa-panel > wa-text-view",
                "default": ".tmodaldialog > .tpanel > .tsay"
            },
            "warning": {
                "shadowroot": "wa-dialog",
                "default": ".ui-dialog > .ui-dialog-titlebar"
            },
            "news": {
                "shadowroot": "wa-dialog> .dict-tpanel > .dict-tsay",
                "default": ".tmodaldialog > .tpanel > .tsay"
            },
            "browse": {
                "shadowroot": "[style*='fwskin_seekbar_ico']"
            }
        }

        if self.webapp_shadowroot():
            return selectors[screen_type]["shadowroot"]
        else:
            return selectors[screen_type]["default"]

    def check_browse_screen(self):
        """
        [Internal]

        Checks if the browse screen is displayed.
        """

        selector = self.browse_screen_selectors()

        return self.check_screen_element(term=selector, scraptype=enum.ScrapType.CSS_SELECTOR, check_error=False)

    def check_coin_screen(self):
        """
        [Internal]

        Checks if the coin screen is displayed.
        """

        selector = self.coin_screen_selectors()

        return self.check_screen_element(term=self.language.coins, selector=selector, check_error=False)
    
    def check_warning_screen(self):
        """
        [Internal]

        Checks if the warning screen is displayed.
        """

        selector = self.warning_screen_selectors()

        return self.check_screen_element(term=self.language.warning, selector=selector, check_error=False)
    
    def check_news_screen(self):
        """
        [Internal]

        Checks if the news screen is displayed.
        """
        selector = self.news_screen_selectors()

        news = self.check_screen_element(term=self.language.news, selector=selector, check_error=False)
        text_inside_iframe = self.check_screen_element(term=self.language.news, selector='header', check_error=False, twebview=True)
        element_on_screen = news or text_inside_iframe
        return element_on_screen
    
    def check_screen(self):
        """
        [Internal]

        Checks if any of the screens (warning, coin, news) are displayed.
        """

        return any([self.check_warning_screen(), self.check_coin_screen(), self.check_news_screen(), self.check_browse_screen()])

    def close_coin_screen(self):
        """
        [Internal]

        Closes the coin screen.

        Usage:

        >>> # Calling the method:
        >>> self.close_coin_screen()
        """

        logger().debug('Closing coin screen!')

        selector = self.coin_screen_selectors()

        soup = self.get_current_DOM()
        modals = self.zindex_sort(soup.select(selector), True)
        if modals and self.check_coin_screen():
            self.SetButton(self.language.shortconfirm)

    def close_coin_screen_after_routine(self):
        """
        [internal]
        This method is responsible for closing the "coin screen" that opens after searching for the routine
        """
        if self.webapp_shadowroot():
            dialog_term = 'wa-tab-page > wa-dialog'
            workspace_term = 'wa-tab-page > wa-dialog'
            coin_term = f'wa-dialog > .dict-tpanel > [caption ={self.language.coins}]'
        else:
            dialog_term = '.tmodaldialog'
            workspace_term = '.workspace-container'
            coin_term = '.tmodaldialog > .tpanel > .tsay'

        self.wait_element_timeout(term=workspace_term, scrap_type=enum.ScrapType.CSS_SELECTOR,
            timeout = self.config.time_out, main_container="body", check_error = False)

        tmodaldialog_list = []

        endtime = time.time() + self.config.time_out
        while(time.time() < endtime and not tmodaldialog_list):
            try:
                soup = self.get_current_DOM()
                tmodaldialog_list = soup.select(dialog_term)

                self.wait_element_timeout(term=self.language.coins, scrap_type=enum.ScrapType.MIXED,
                 optional_term=coin_term, timeout=10, main_container = "body", check_error = False)

                tmodal_coin_screen = self.web_scrap(term=self.language.coins, scrap_type=enum.ScrapType.MIXED,
                    optional_term=coin_term, main_container="body", check_error = False, check_help = False)

                if tmodal_coin_screen:
                    tmodal_coin_screen = next(iter(tmodal_coin_screen), None)

                if tmodal_coin_screen and tmodal_coin_screen in tmodaldialog_list:
                    tmodaldialog_list.remove(tmodal_coin_screen.parent.parent)

                self.close_coin_screen()

                if self.check_screen():
                    return

            except Exception as e:
                logger().exception(str(e))


    def close_warning_screen(self):
        """
        [Internal]
        Closes the warning screen.

        Usage:
        >>> # Calling the method:
        >>> self.close_warning_screen()
        """

        logger().debug('Closing warning screen!')

        selector = self.warning_screen_selectors()

        time.sleep(1)
        soup = self.get_current_DOM()
        modals = self.zindex_sort(soup.select(selector), True)
        if modals and self.check_warning_screen():
            self.set_button_x(check_error=False)


    def close_warning_screen_after_routine(self):
        """
        [internal]
        This method is responsible for closing the "warning screen" that opens after searching for the routine
        """
        title_term = f'wa-dialog [title={self.language.warning}]'

        self.wait_element_timeout(term=self.language.warning, scrap_type=enum.ScrapType.MIXED,
                                  optional_term=title_term, main_container="body", check_error=False, timeout=28)

        warning_screen = self.web_scrap(term=self.language.warning, scrap_type=enum.ScrapType.MIXED,
            optional_term=title_term, main_container="body", check_error = False, check_help = False)

        if warning_screen:
            warning_screen = next(iter(warning_screen), None)
            opened = True

            timeout = min(30, self.config.time_out)
            endtime = time.time() + timeout
            while (time.time() < endtime and opened):
                self.close_warning_screen()

                opened = self.web_scrap(term=self.language.warning, scrap_type=enum.ScrapType.MIXED,
            optional_term=title_term, main_container="body", check_error = False, check_help = False)


    def close_news_screen(self, check_error=True):
        """
        [Internal]

        Closes the news do programa screen.

        :param check_error: If False, a failure to click the close button does not fail the test. - **Default:** True
        :type check_error: bool

        Usage:

        >>> # Calling the method:
        >>> self.close_news_screen()
        """

        logger().debug('Closing news screen!')

        selector = self.news_screen_selectors()

        soup = self.get_current_DOM()
        modals = self.zindex_sort(soup.select(".tmodaldialog, wa-dialog"), True)
        if modals and self.check_news_screen():
            logger().info('News screen found, clicking on close button...')
            self.SetButton(self.language.close, check_error=check_error)

    def close_news_screen_after_routine(self):
        """
        [internal]
        This method is responsible for closing the "news screen" that opens after searching for the routine
        """

        tmodaldialog_list = []

        endtime = time.time() + self.config.time_out
        while(time.time() < endtime and not tmodaldialog_list):
            try:
                soup = self.get_current_DOM()
                tmodaldialog_list = soup.select('.tmodaldialog')

                self.wait_element_timeout(term=self.language.news, scrap_type=enum.ScrapType.MIXED,
                 optional_term=".tsay", timeout=10, main_container = "body", check_error = False)

                tmodal_news_screen = self.web_scrap(term=self.language.news, scrap_type=enum.ScrapType.MIXED,
                    optional_term=".tmodaldialog > .tpanel > .tsay", main_container="body", check_error = False, check_help = False)

                if tmodal_news_screen:
                    tmodal_news_screen = next(iter(tmodal_news_screen), None)

                if tmodal_news_screen and tmodal_news_screen in tmodaldialog_list:
                    tmodaldialog_list.remove(tmodal_news_screen.parent.parent)

                self.close_news_screen()

                if self.check_screen():
                    return

            except Exception as e:
                logger().exception(str(e))

    def close_resolution_screen(self):
        """
        [Internal]

        Closes the Alert of resolution screen.

        Usage:

        >>> # Calling the method:
        >>> self.close_resolution_screen()
        """
        endtime = time.time() + self.config.time_out
        container = self.get_current_container()
        while (time.time() < endtime and container and self.element_exists(term="img[src*='fwskin_alert_ico.png']", scrap_type=enum.ScrapType.CSS_SELECTOR)):
            self.SetButton(self.language.close)
            time.sleep(1)
        self.wait_element_timeout(term="[name='cGetUser']", scrap_type=enum.ScrapType.CSS_SELECTOR, timeout = self.config.time_out, main_container='body')


    def set_log_info(self):
        """
        [Internal]
        Fills the log information needed by opening the About page.

        Usage:

        >>> # Calling the method:
        >>> self.set_log_info()
        """

        logger().info('Getting log info')

        if self.webapp_shadowroot():
            term_dialog = 'wa-dialog'
        else:
            term_dialog = '.tmodaldialog'

        from tir.technologies.core.events import emit
        emit('route.set_lateral_menu', self.language.menu_about, save_input=False)
        self.wait_element(term=term_dialog, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")
        self.wait_until_to(expected_condition = "presence_of_all_elements_located", element = term_dialog, locator= By.CSS_SELECTOR)

        soup = self.get_current_DOM()
        if self.webapp_shadowroot():
            labels = list(soup.select("wa-dialog .dict-tpanel .dict-tsay"))
            release_element = next(iter(filter(lambda x: x.attrs['caption'].startswith(self.language.release), labels)), None)
            database_element = next(iter(filter(lambda x: x.attrs['caption'].startswith(self.language.topdatabase), labels)), None)
            lib_element = next(iter(filter(lambda x: x.attrs['caption'].startswith(self.language.libversion), labels)), None)
            build_element = next(iter(filter(lambda x: x.attrs['caption'].startswith(self.language.build), labels)), None)

        else:
            labels = list(soup.select(".tmodaldialog .tpanel .tsay"))
            release_element = next(iter(filter(lambda x: x.text.startswith(self.language.release), labels)), None)
            database_element = next(iter(filter(lambda x: x.text.startswith(self.language.topdatabase), labels)), None)
            lib_element = next(iter(filter(lambda x: x.text.startswith(self.language.libversion), labels)), None)
            build_element = next(iter(filter(lambda x: x.text.startswith(self.language.build), labels)), None)

        if release_element:
            release = release_element.text.split(":")[1].strip() if release_element.text else release_element.attrs['caption'].split(":")[1].strip()
            self.log.release = release
            self.log.version = release.split(".")[0]

        if database_element:
            self.log.database = database_element.text.split(":")[1].strip() if database_element.text else database_element.attrs['caption'].split(":")[1].strip()

        if build_element:
            self.log.build_version = build_element.text.split(":")[1].strip() if build_element.text else build_element.attrs['caption'].split(":")[1].strip()

        if lib_element:
            self.log.lib_version = lib_element.text.split(":")[1].strip() if lib_element.text else lib_element.attrs['caption'].split(":")[1].strip()

        self.SetButton(self.language.close)

        if self.webapp_shadowroot():
            self.wait_element(term=self.language.close, scrap_type=enum.ScrapType.MIXED,
                            optional_term='wa-button, button, .thbutton', presence=False)

    def set_log_info_tss(self):
        """
        [Internal]

        Fills the log information for TSS by opening the About screen and extracting version data.
        """
        self.log.execution_id = self.config.execution_id
        self.log.issue = self.config.issue

        label_element = None

        self.SetButton("Sobre...")

        soup = self.get_current_DOM()
        endtime = time.time() + self.config.time_out
        while(time.time() < endtime and not label_element):
            soup = self.get_current_DOM()
            if self.webapp_shadowroot():
                container = self.get_current_shadow_root_container()
                if container.has_attr('title') and "Sobre o TSS..." in container.get('title'):
                    element_header = self.driver.execute_script("return arguments[0].shadowRoot.querySelector('wa-dialog-header')",self.soup_to_selenium(container))
                    if element_header:
                        label_element = element_header
                else:
                    label_element = soup.find_all("label", string="Versão do TSS:")

        if not label_element:
            raise ValueError("SetupTss fail about screen not found")

        if self.webapp_shadowroot():
            shadowroot_labels = self.driver.execute_script("return arguments[0].querySelectorAll('wa-text-view')",self.soup_to_selenium(container))
            labels = list(map(lambda x: x.text, shadowroot_labels))
        else:
            labels = list(map(lambda x: x.text, soup.select("label")))
        label = labels[labels.index("Versão do TSS:")+1]
        self.log.release = next(iter(re.findall(r"[\d.]*\d+", label)), None)

        if self.webapp_shadowroot():
            self.driver.execute_script("return arguments[0].shadowRoot.querySelector('button').click()",element_header)
        else:
            self.SetButton('x')

    def set_log_info_config(self):
        """
        [Internal]

        Fills the log information from the config.json file values (release, database, build version, lib version).
        Used as an alternative to set_log_info when log_info_config is enabled.
        """

        if self.config.release:
            self.log.release = self.config.release
            self.log.version = self.config.release.split('.')[0]

        if self.config.top_database:
            self.log.database = self.config.top_database

        if self.config.build_version:
            self.log.build_version = self.config.build_version

        if self.config.lib_version:
            self.log.lib_version = self.config.lib_version


    def get_language(self):
        """
        [Internal]

        Gets the current language of the html.

        :return: The current language of the html.
        :rtype: str

        Usage:

        >>> # Calling the method:
        >>> language = self.get_language()
        """
        language = self.driver.find_element(By.CSS_SELECTOR, "html").get_attribute("lang")
        return language

    def Program(self, program_name, program_desc: str = ""):
        """
        Method that sets the program in the initial menu search field.

        .. note::
            Only used when the Initial Program is the module Ex: SIGAFAT.

        :param program_name: The program name
        :type program_name: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.Program("MATA020")
        """
        self.config.routine_type = 'Program'
        self.config.routine = program_name

        if self.config.log_info_config:
            self.set_log_info_config()

        if self.config.new_log:
            if not self.log.release:
                self.log_error_newlog()

        if not self.log.program:
            self.log.program = program_name
        self.set_program(program_name)


    def set_program(self, program_name, program_desc: str = ""):
        """
        [Internal]

        Method that sets the program in the initial menu search field.

        :param program_name: The program name
        :type program_name: str

        Usage:

        >>> # Calling the method:
        >>> self.set_program("MATA020")
        """

        cget_term = '[name=cGet]'
        try:
            logger().info(f"Setting program: {program_name}")

            self.escape_to_main_menu()

            # If restart() already handled set_program via emit, skip the rest.
            # Flag lives on self.config (shared singleton) since PouiInternal may set it.
            if getattr(self.config, '_program_set_by_restart', False):
                self.config._program_set_by_restart = False
                logger().debug(f"Program '{program_name}' already set by restart, skipping.")
                return

            self.wait_element(term=cget_term, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")

            soup = self.get_current_DOM()
            tget = next(iter(soup.select(cget_term)), None)
            if tget:
                if self.webapp_shadowroot():
                    tget_img = next(iter(tget.select(".button-image")), None)
                    s_tget_img = lambda: self.soup_to_selenium(tget_img)

                    s_tget = lambda: self.soup_to_selenium(tget)
                    tget_input = self.find_child_element('input', s_tget())[0]
                else:
                    tget_input = next(iter(tget.select("input")), None)
                    tget_img = next(iter(tget.select("img")), None)
                    if tget_img is None or not self.element_is_displayed(tget_img):
                        self.log_error("Couldn't find Program field.")
                    s_tget = lambda : self.driver.find_element(By.XPATH, xpath_soup(tget_input))
                    s_tget_img = lambda : self.driver.find_element(By.XPATH, xpath_soup(tget_img))
                    self.wait_until_to( expected_condition = "element_to_be_clickable", element = tget_input, locator = By.XPATH )

                self.double_click(s_tget())
                self.set_element_focus(s_tget())
                self.send_keys(s_tget(), Keys.HOME)
                ActionChains(self.driver).key_down(Keys.SHIFT).send_keys(Keys.END).key_up(Keys.SHIFT).perform()

                if self.webapp_shadowroot():
                    self.find_child_element('input', s_tget())
                else:
                    self.wait_until_to( expected_condition = "element_to_be_clickable", element = tget_input, locator = By.XPATH )

                self.send_keys(s_tget(), program_name)
                current_value = self.get_web_value(s_tget()).strip()

                endtime = time.time() + self.config.time_out
                while(time.time() < endtime and current_value != program_name):
                    self.send_keys(s_tget(), Keys.BACK_SPACE)
                    if not self.webapp_shadowroot():
                        self.wait_until_to( expected_condition = "element_to_be_clickable", element = tget_input, locator = By.XPATH, timeout=True)

                    self.send_keys(s_tget(), program_name)
                    current_value = self.get_web_value(s_tget()).strip()

                if current_value.strip() != program_name.strip():
                    self.log_error(f"Couldn't fill program input - current value:  {current_value} - Program: {program_name}")
                self.set_element_focus(s_tget_img())

                if self.webapp_shadowroot():
                    self.find_child_element('input', s_tget())
                else:
                    self.wait_until_to( expected_condition = "element_to_be_clickable", element = tget_input, locator = By.XPATH )

                self.wait_until_to( expected_condition = "element_to_be_clickable", element = tget_img, locator = By.XPATH )

                # Captura o estado do menu antes de acionar a lupa. A partir
                # dele validamos se o clique realmente abriu a rotina, em vez
                # de assumir sucesso apenas porque o clique foi disparado.
                state_before = self.capture_screen_state()

                # Regra específica do set_program: a rotina só é considerada
                # aberta quando houve uma transição de tela E o campo/lupa de
                # busca de programa deixou de estar visível. Enquanto a lupa
                # permanecer visível, o menu ainda está na tela e a rotina não
                # foi carregada.
                program_opened = False
                endtime = time.time() + self.config.time_out
                while time.time() < endtime and not program_opened:
                    self.send_action(self.click, s_tget_img)

                    transition_reason = self.has_screen_transition(
                        state_before=state_before,
                        clicked_element=s_tget_img(),
                    )

                    program_opened = self.is_strong_transition(transition_reason)

                    if program_opened:
                        logger().debug(f"Program '{program_name}' opened")
                        break

                self.wait_element_is_not_displayed(tget_img)
                self.close_news_screen()

            if self.config.initial_program.lower() == 'sigaadv':
                self.close_warning_screen_after_routine()
                self.close_coin_screen_after_routine()
                self.close_news_screen_after_routine()

        except AssertionError as error:
            logger().exception(f"Warning set program raise AssertionError: {str(error)}")
            raise error
        except Exception as e:
            logger().exception(str(e))


    def escape_to_main_menu(self):
        """[Internal]

        Tries to navigate back to the main menu screen by sending ESC keys and closing open dialogs.
        Waits until the menu is visible and there is only one dialog layer.

        :return: None
        """
        success = False
        container_term = 'wa-dialog'

        self.wait_blocker()

        endtime = time.time() + self.config.time_out /2
        while time.time() < endtime and not success:
            logger().info('Escape to menu')
            ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()

            if any([self.check_warning_screen(), self.check_coin_screen(), self.check_news_screen()]) \
                and self.check_layers(container_term) > 1:
                logger().info('Found layers after Escape to menu')
                self.close_screen_before_menu()

            menu_screen = self.check_tmenu_screen()
            container_layers = self.check_layers(container_term) == 1
            success = menu_screen and container_layers

            logger().debug(f'Check Menu Screen: {menu_screen}')
            logger().debug(f'wa-dialog layers: {container_layers}')

        if not success:
            self.restart_counter += 1
            self.log_error('Home screen not found!')     
        
        # wait trasitions between screens to avoid errors in layers number
        self.wait_element_timeout(term=container_term, scrap_type=enum.ScrapType.CSS_SELECTOR,
                                    position=2, timeout=6, main_container='body')

    def check_layers(self, term):
        """
        [Internal]

        Counts the number of visible elements matching the given CSS term on the current DOM.

        :param term: The CSS selector to count visible elements.
        :type term: str

        :return: The count of displayed elements matching the term.
        :rtype: int
        """

        soup = self.get_current_DOM()

        return len(list(filter(lambda x: self.element_is_displayed(x), soup.select(term))))

    def standard_search_field(self, term: str, name_attr: bool = False, send_key: bool = False) -> None:
        """
        [Internal]

        Internal implementation of the lookup (F3) action, called internally by the public F3 method.

        Locates the target field and retries, alternating between clicking the lookup icon and
        sending the F3 key to the field, until a new container (the search/query modal) is detected
        or the configured time_out is reached. Each attempt waits up to (self.config.time_out / 5)
        seconds for the new container before switching strategy and trying again.

        :param term: Label or internal name of the field to search.
        :type term: str
        :param name_attr: If True, searches the field by its name attribute instead of its label. - **Default:** False
        :type name_attr: bool
        :param send_key: If True, always opens the search window by sending the F3 key to the field, instead of clicking the lookup icon. - **Default:** False
        :type send_key: bool

        .. note::
            If the field itself cannot be found on the screen, this method fails the test case
            through log_error. If the field is found but the new container doesn't open within
            time_out, the method does **not** fail the test case; it only logs the failure for
            debugging purposes.
        """

        success = False
        attempt = 0

        logger().info(f"Looking for field {term} for F3 action...")

        if name_attr:
            self.wait_element(term=f"[name$='{term}']", scrap_type=enum.ScrapType.CSS_SELECTOR)
        else:
            self.wait_element(term)
        
        element = self.get_field(term,name_attr)
        
        if not(element):
            self.log_error(f"Couldn't find field {term} for F3 action")

        logger().info("Field found successfully!")
        logger().debug("Trying to open new container...")

        container_id_before = self.get_current_container().get('id')
        container_id_after = container_id_before
        endtime = time.time() + self.config.time_out

        while (time.time() < endtime and not success):

            if attempt > 0:
                logger().debug("Trying again...")
            
            if (not send_key and attempt % 2 == 0):
                logger().debug("Clicking on search icon")
                icon = next(iter(element.select("img[src*=fwskin_icon_lookup], img[src*=btpesq_mdi], [style*=fwskin_icon_lookup], [style*=btpesq_mdi]")), None)
                if icon is not None:
                    icon_s = self.soup_to_selenium(icon)
                    self.click(icon_s)
                else:
                    logger().debug("Search icon not found on this attempt")
            else:
                logger().debug("Sending F3 to input field")
                input_field = lambda: self.driver.find_element(By.XPATH, xpath_soup(element))
                self.set_element_focus(input_field())
                self.send_keys(input_field(), Keys.F3)

            logger().debug("Waiting for new container")
            endtime_internal = time.time() + (self.config.time_out / 5)

            while (time.time() < endtime_internal):

                container_id_after = self.get_current_container().get('id')

                if container_id_after and container_id_before != container_id_after:
                    success = True
                    break

                time.sleep(0.5)
            
            attempt += 1        

        if success:
            logger().debug(f"Success! New container opened after {attempt} attempt(s).")
        else:
            logger().debug(f"Failed! New container didn't open after {attempt} attempt(s).")

        logger().debug(f"Container ID: before = {container_id_before} / after = {container_id_after}")
        logger().info("Action F3 executed!")

    def SearchBrowse(self, term=None, key=None, identifier=None, index=False, column=None, filters=None):
        """
        Searchs a term on Protheus Webapp.

        It will search using the default search key, but if a **key** is provided
        it will search using the chosen key.

        It will search using the first search box on the screen, but if an **identifier**
        is provided, it will search on the chosen search box.

        :param term: The term that must be searched.
        :type term: str
        :param key: The search key to be chosen on the search dropdown. - **Default:** None
        :type key: str
        :param identifier: The identifier of the search box. If none is provided, it defaults to the first of the screen. - **Default:** None
        :type identifier: str
        :param index: Whether the key is an index or not. - **Default:** False
        :type index: bool
        :param column: The search column to be chosen on the search dropdown. Case and spaces are ignored, and the "*" of the column header can be omitted. - **Default:** None
        :type column: str
        :param filters: List of dictionaries to apply browse filters before searching.
         Each dictionary key must be the field label and its value must be the filter value.
         - **Default:** None
        :type filters: list[dict[str, str]]

        .. note::
            When used with the **New Browse** (kendo-grid), this method automatically removes all
            active filters before performing the search, ensuring the results are not affected by
            previously applied filter conditions.

        Usage:

        >>> # To search using the first search box and default search key:
        >>> oHelper.SearchBrowse("D MG 001")
        >>> #------------------------------------------------------------------------
        >>> # To search using the first search box and a chosen key:
        >>> oHelper.SearchBrowse("D MG 001", key="Branch+id")
        >>> #------------------------------------------------------------------------
        >>> # To search using a chosen search box and the default search key:
        >>> oHelper.SearchBrowse("D MG 001", identifier="Products")
        >>> #------------------------------------------------------------------------
        >>> # To search using a chosen search box and a chosen search key:
        >>> oHelper.SearchBrowse("D MG 001", key="Branch+id", identifier="Products")
        >>> #------------------------------------------------------------------------
        >>> # To search using an index instead of name for the search key:
        >>> oHelper.SearchBrowse("D MG 001", key=2, index=True)
        >>> #------------------------------------------------------------------------
        >>> # To search using the first search box and a chosen column:
        >>> oHelper.SearchBrowse("D MG 001", column="Nome")
        >>> #------------------------------------------------------------------------
        >>> # To search using the first search box and chosen columns:
        >>> oHelper.SearchBrowse("D MG 001", column="Nome, Filial*, ColumnX, AnotherColumnY")
        >>> #------------------------------------------------------------------------
        >>> # To search using browse filters:
        >>> filters = [
        ...     {
        ...         'Filial': 'D MG 01',
        ...         'Cod Grupo': 'SQA2'
        ...     }
        ... ]
        >>> oHelper.SearchBrowse("D MG 001", key="Branch+id", filters=filters)
        >>> #------------------------------------------------------------------------
        """

        self.wait_blocker()

        logger().info(f"Searching: {term}")
        browse_div = self._find_search_browse()

        if self._is_new_browse():
            search_text = self.longest_word(term)
            self._simple_search_thf_browse(search_text, browse_div)
        else:
            self._search_browse_legacy(term, key, identifier, index, column, browse_div)

    def _simple_search_thf_browse(self, search_text, browse_div):
        search_input = browse_div.select_one('po-input[p-icon="ICON_SEARCH"] input')

        if not search_input:
            logger().warning("_simple_search_thf_browse: couldn't find po-input[p-icon='ICON_SEARCH'] input")
            return

        selenium_input = lambda: self.soup_to_selenium(search_input)

        current_value = ''
        try_counter = 1
        endtime = time.time() + self.config.time_out

        while time.time() < endtime and current_value.strip() != search_text.strip():
            try:
                self.set_element_focus(selenium_input())
                self.click(selenium_input())
                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(Keys.CONTROL).perform()
                ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                    Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()

                self.try_send_keys(selenium_input, search_text, try_counter)

                current_value = self.get_web_value(selenium_input())
                if not current_value:
                    current_value = ''

                try_counter += 1
                if try_counter > 3:
                    try_counter = 1

                time.sleep(0.5)

            except Exception as e:
                logger().debug(f"_simple_search_thf_browse: exception filling input - {str(e)}")
                try_counter += 1
                if try_counter > 3:
                    try_counter = 1

        if current_value.strip() != search_text.strip():
            self.log_error(f"_simple_search_thf_browse: couldn't fill search input with value '{search_text}'")
            return

    def _is_new_browse(self, throw_error=True, timeout=None):
        browse_div = self._find_search_browse(throw_error=throw_error, timeout=timeout)

        return browse_div.name == 'thf-grid' if browse_div else False

    def longest_word(self, string):
        words = string.split()

        if not words:
            return ""

        return max(words, key=len)


    def _search_browse_legacy(self, term, key, identifier, index, column, browse_div=None):
        """This method fill SearchBrowse

        :param term:
        :param key:
        :param identifier:
        :param index:
        :param column:
        :return:
        """
        if index and isinstance(key, int):
            key -= 1

        browse_elements = self.get_search_browse_elements(
            panel_name=identifier,
            browse_div=browse_div
        )

        if key:
            self.search_browse_key(key, browse_elements, index)
        elif column:
            self.search_browse_column(column, browse_elements, index)

        self.fill_search_browse(term, browse_elements)


    def get_search_browse_elements(self, panel_name=None, browse_div=None):
        """
        [Internal]

        Returns a tuple with the search browse elements in this order:
        Key Dropdown, Input, Icon.
        
        Retry logic is applied with timeout of (time_out / 3) seconds.

        :param panel_name: The identifier of the search box. If none is provided, it defaults to the first of the screen. - **Default:** None
        :type panel_name: str
        
        :param browse_div: Pre-fetched browse div element. If None, _find_search_browse() is called. - **Default:** None
        :type browse_div: BeautifulSoup.Tag or None

        :return: Tuple with the Key Dropdown, Input and Icon elements of a search box.
        :rtype: Tuple of Beautiful Soup objects.

        Usage:

        >>> # Calling the method:
        >>> search_elements = self.get_search_browse_elements("Products")
        """

        success = False
        browse_tget = None
        browse_key = None
        browse_input = None
        browse_icon = None

        endtime = time.time() + self.config.time_out / 3
        while (time.time() < endtime and not success):

            search_browse = browse_div or self._find_search_browse(panel_name=panel_name)

            if not search_browse:
                logger().debug("search_browse not found, trying again...")
                time.sleep(1)
                continue

            if  len(search_browse.select(".dict-tget")) < 1:
                logger().debug("'.dict-tget' element not found, trying again...")
                time.sleep(1)
                continue

            if len(search_browse.select(".dict-tbutton")) < 1:
                logger().debug("'.dict-tbutton' element not found, trying again...")
                time.sleep(1)
                continue

            if len(search_browse.select(".dict-tget")[0].select(".button-image")) < 1:
                logger().debug("'.button-image' element not found, trying again...")
                time.sleep(1)
                continue

            browse_tget = search_browse.select(".dict-tget")[0]
            browse_key = search_browse.select(".dict-tbutton")[0]
            browse_input = browse_tget
            browse_icon = browse_tget.select(".button-image")[0]

            success = True

        if not (browse_key and browse_input and browse_icon):
            self.log_error("Search Browse elements doesn''t found!")

        return (browse_key, browse_input, browse_icon)

    def _find_search_browse(self, panel_name=None, throw_error=True, timeout=None):

        container_term = 'wa-tab-page > wa-dialog'
        container = None
        elements_soup = []
        browse_div = []

        endtime = time.time() + (timeout if timeout is not None else self.config.time_out)
        while (time.time() < endtime and not browse_div):
            search_index = self.get_panel_name_index(panel_name) if panel_name else 0
            soup = self.get_current_DOM()
            containers = self.zindex_sort(soup.select(container_term), reverse=True)
            container = next(iter(containers), None)
            elements_soup = []

            if container:
                elements_soup = container.select("[style*='fwskin_seekbar_ico']")
                elements_soup = list(filter(lambda x: self.element_is_displayed(x), elements_soup)) if elements_soup else []

            if elements_soup:
                if elements_soup and len(elements_soup) - 1 >= search_index:
                    browse_div = elements_soup[search_index].find_parent()
            else:
                browse_div = self._get_thf_grid()

        if not browse_div:
            if throw_error:
                self.log_error("Couldn't find search browse.")
            else:
                return None

        return browse_div


    def _get_webapp_version(self):
        try:
            script = self.driver.execute_script(
                        "return (typeof app !== 'undefined' && app && app.VERSION)"
                        " ? app.VERSION"
                        " : ((typeof window !== 'undefined' && typeof window.getApplicationVersion === 'function')"
                        " ? window.getApplicationVersion()"
                        " : null)"
                    )
            return script
        except Exception as e:
            logger().debug(f"_get_webapp_version: exception while trying to get webapp version: {e}")
            return None


    def _get_thf_grid(self):
        elements_soup = []

        soup = self.get_current_DOM(twebview=True)
        container = soup.select_one("body")
        elements_soup = container.select_one("kendo-grid-toolbar")
        if elements_soup:
            browse_div = elements_soup.find_parent('thf-grid')
            return browse_div


    def search_browse_key(self, search_key, search_elements, index=False):
        """
        [Internal]

        Chooses the search key to be used during the search.

        :param search_key: The search key to be chosen on the search dropdown
        :type search_key: str
        :param search_elements: Tuple of Search elements
        :type search_elements: Tuple of Beautiful Soup objects
        :param index: Whether the key is an index or not.
        :type index: bool

        Usage:

        >>> #Preparing the tuple:
        >>> search_elements = self.get_search_browse_elements("Products")
        >>> # Calling the method:
        >>> self.search_browse_key("Branch+Id", search_elements)

        """

        if self.webapp_shadowroot():
            main_container = 'wa-dialog'
            radio_term = '.dict-tradmenu'
        else:
            main_container = '.tmodaldialog,.ui-dialog'
            radio_term = '.tradiobuttonitem input'

        tradiobuttonitens = None

        success = False
        if index and not isinstance(search_key, int):
            self.log_error("If index parameter is True, key must be a number!")

        sel_browse_key = lambda: self.driver.find_element(By.XPATH, xpath_soup(search_elements[0]))

        self.wait_element(term="[style*='fwskin_seekbar_ico']", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container=main_container)
        self.wait_until_to( expected_condition = "element_to_be_clickable", element = search_elements[0], locator = By.XPATH)
        self.set_element_focus(sel_browse_key())
        self.driver.switch_to.default_content()
        menu_tab = lambda: self.element_exists(term=radio_term, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")
        endtime = time.time() + self.config.time_out
        while time.time() < endtime and not menu_tab():
            self.click(sel_browse_key())

        if not index:
            if self.webapp_shadowroot():
                search_key = re.sub(r"(\s)?(\.+$)?", '', search_key.strip()).lower()
            else:
                search_key = re.sub(r"\.+$", '', search_key.strip()).lower()

            endtime = time.time() + self.config.time_out
            while time.time() < endtime and not tradiobuttonitens:
                """
                    TODO: Check whether "tradiobuttonitems" should be used as the loop condition.
                    It only contains the divs found in radio_menu, not the elements matching "search_key".
                    Suggestion: Use the "success" variable as the loop condition.
                """
                soup = self.get_current_DOM()
                radio_menu_elements = soup.select(radio_term)
                radio_menu_elements_filtered = list(filter(lambda x: self.element_is_displayed(x), radio_menu_elements))
                radio_menu = next(iter(radio_menu_elements_filtered), None)

                if radio_menu:
                    if self.webapp_shadowroot():
                        tradiobuttonitens = self.find_child_element('div', radio_menu)
                        tradiobuttonitens_ends_dots = list(filter(lambda x: re.search(r"\.\.$", x.text), tradiobuttonitens))
                        tradiobuttonitens_not_ends_dots = list(
                            filter(lambda x: not re.search(r"\.\.$", x.text), tradiobuttonitens))
                    else:
                        tradiobuttonitens_ends_dots = list(
                            filter(lambda x: re.search(r"\.\.$", x.next.text), radio_menu))
                        tradiobuttonitens_not_ends_dots = list(
                            filter(lambda x: not re.search(r"(\.\.)$", x.next.text), radio_menu))

                    if tradiobuttonitens_not_ends_dots:
                        try_click = 0
                        while not success and try_click < 3:
                            if self.webapp_shadowroot():
                                radio = next(iter(list(filter(lambda x: search_key in re.sub(r"(\s)?(\.+$)?", '', x.text).lower() , tradiobuttonitens_not_ends_dots))), None)
                                if radio:
                                    radio.find_element(By.TAG_NAME, 'input').click()
                                    success = self.check_input_radio(radio)
                            else:
                                radio = next(iter(list(filter(lambda x: search_key in re.sub(r"\.+$", '', x.text.strip()).lower() , tradiobuttonitens_not_ends_dots))), None)
                                if radio:
                                    self.wait_until_to( expected_condition = "element_to_be_clickable", element = radio, locator = By.XPATH )
                                    self.click(self.soup_to_selenium(radio))
                                    success = self.check_input_radio(radio)
                            try_click += 1

                    if tradiobuttonitens_ends_dots and not success and self.config.initial_program.lower() != "sigaadv":
                        for element in tradiobuttonitens_ends_dots:
                            if self.webapp_shadowroot():
                                selenium_input = element.find_element(By.TAG_NAME, 'input')
                                self.click(selenium_input)
                            else:
                                self.wait_until_to( expected_condition = "element_to_be_clickable", element = element, locator = By.XPATH )
                                selenium_input = lambda : self.soup_to_selenium(element)
                                self.click(selenium_input())
                            time.sleep(1)

                            try_get_tooltip = 0
                            while (not success and try_get_tooltip < 3):
                                soup = self.get_current_DOM()
                                radio_menu = next(iter(soup.select(radio_term)),None) if self.webapp_shadowroot() else soup.select(radio_term)
                                success = "title" in radio_menu.attrs and  search_key in re.sub(' ', '',  radio_menu['title']).lower()
                                if not success:
                                    success = self.check_element_tooltip(element, search_key, contains=True)
                                try_get_tooltip += 1

                            if success:
                                break
                            elif self._get_webapp_version() and self._get_webapp_version().split('-')[0] >= "4.6.4":
                                self.driver.switch_to.default_content()
                                soup = self.get_current_DOM()
                                if self.webapp_shadowroot():
                                    remove_focus = soup.select('body')[0]
                                    ActionChains(self.driver).move_to_element(self.soup_to_selenium(remove_focus)).perform()
                            else:
                                pass
                    if tradiobuttonitens_ends_dots and not success and self.config.initial_program.lower() == "sigaadv":
                        for element in tradiobuttonitens_ends_dots:

                            old_value = self.search_browse_key_input_value(search_elements[1])

                            if tradiobuttonitens.index(element) == 0:
                                self.wait_until_to( expected_condition = "element_to_be_clickable", element = tradiobuttonitens_ends_dots[1], locator = By.XPATH )
                                self.click(self.soup_to_selenium(tradiobuttonitens_ends_dots[1]))

                                while(old_value == self.search_browse_key_input_value(search_elements[1])):
                                    time.sleep(0.1)
                                old_value = self.search_browse_key_input_value(search_elements[1])

                                if not self.driver.find_elements(By.CSS_SELECTOR, ".tradiobuttonitem input"):
                                    self.get_current_DOM()
                                    self.set_element_focus(sel_browse_key())
                                    self.click(sel_browse_key())
                                    self.driver.switch_to.default_content()


                            if self.webapp_shadowroot():
                                selenium_input = element.find_element(By.TAG_NAME, 'input')
                                self.click(selenium_input)
                            else:
                                self.wait_until_to( expected_condition = "element_to_be_clickable", element = element, locator = By.XPATH )
                                self.click(self.soup_to_selenium(element))

                            while(old_value == self.search_browse_key_input_value(search_elements[1])):
                                time.sleep(0.1)

                            input_value = re.sub(' ', '', self.search_browse_key_input_value(search_elements[1]).strip().lower())
                            search_key = re.sub(' ', '', search_key.lower().strip())

                            if self.webapp_shadowroot() and not input_value:
                                selenium_element = self.soup_to_selenium(search_elements[1])
                                input_value =  re.sub(' ', '', selenium_element.get_attribute('placeholder').strip().lower())

                            success = search_key in input_value

                            if success:
                                break
                            else:
                                pass

            if not success:
                self.log_error(f"Couldn't search the key: {search_key} on screen.")

        else:
            endtime = time.time() + self.config.time_out
            while time.time() < endtime and not tradiobuttonitens:
                soup = self.get_current_DOM()
                if self.webapp_shadowroot():
                    waradio = soup.select("wa-radio")
                    if waradio:
                        tradiobuttonitens = self.driver.execute_script("return arguments[0].shadowRoot.querySelectorAll('input')", self.soup_to_selenium(next(iter(waradio))))
                else:
                    tradiobuttonitens = soup.select(".tradiobuttonitem input")

                if tradiobuttonitens:
                    if len(tradiobuttonitens) < search_key + 1:
                        self.log_error("Key index out of range.")
                    trb_input = tradiobuttonitens[search_key]
                    if self.webapp_shadowroot():
                        if trb_input:
                            trb_input.click()
                    else:
                        sel_input = lambda: self.driver.find_element(By.XPATH, xpath_soup(trb_input))
                        self.wait_until_to( expected_condition = "element_to_be_clickable", element = trb_input, locator = By.XPATH )
                        self.click(sel_input())

        while time.time() < endtime and menu_tab():
            bs_radio_menu = self.web_scrap(term=radio_term, scrap_type=enum.ScrapType.CSS_SELECTOR,
                                           main_container='body')
            bs_radio_menu = next(iter(bs_radio_menu))
            self.send_keys(self.soup_to_selenium(bs_radio_menu), Keys.ESCAPE)
            time.sleep(1)

    def check_input_radio(self, element):
        """
        Checks if the div (parent) containing the radio input has the 'selected' class

        :param element: selenium object of the input's parent div
        :type: selenium.webdriver.remote.webelement.WebElement
        :return: True if the parent div has the 'selected' class, False otherwise.
        :rtype: bool

        """
        
        return True if 'selected' in element.get_attribute('class') else False

    def search_browse_column(self, search_column, search_elements, index=False):
        """
        [Internal]

        Chooses the search key to be used during the search.

        Each column is compared with the screen captions ignoring case and spaces.
        If no caption matches, the comparison is tried again also ignoring the "*" character.

        :param search_column: The search Column to be chosen on the search dropdown
        :type search_column: str
        :param search_elements: Tuple of Search elements
        :type search_elements: Tuple of Beautiful Soup objects
        :param index: Whether the key is an index or not.
        :type index: bool

        Usage:

        >>> #Preparing the tuple:
        >>> search_elements = self.get_search_browse_elements("Products")
        >>> # Calling the method:
        >>> self.search_browse_column("Filial*", search_elements)
        """
        main_container = 'wa-dialog'
        menupopup = 'wa-menu-popup.dict-tmenu'
        checkbox_term = "wa-checkbox"

        # The columns to be searched
        search_column_items: list[str] = search_column.split(',')
        search_column_items = [x.strip().lower().replace(" ", "") for x in search_column_items]

        if index and not isinstance(search_column, int):
            self.log_error("If index parameter is True, column must be a number!")

        sel_browse_column = lambda: self.soup_to_selenium(search_elements[0])

        self.wait_element(term="[style*='fwskin_seekbar_ico']", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container=main_container)
        self.wait_until_to( expected_condition = "element_to_be_clickable", element = search_elements[0], locator = By.XPATH)

        self.set_element_focus(sel_browse_column())
        self.click(sel_browse_column())

        self.wait_element_timeout(menupopup, scrap_type=enum.ScrapType.CSS_SELECTOR, timeout=5.0, presence=True, position=0, main_container='body')
        tmenupopup = lambda: next(iter(self.web_scrap(menupopup, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container = "body")), None)

        if not tmenupopup():
            self.log_error("SearchBrowse - Column: couldn't find the new menupopup")

        div_columns = tmenupopup().select_one('.dict-tfolder')
        if div_columns:
            column_button = div_columns.select('wa-tab-button')
            if column_button:
                sel_column_button = self.soup_to_selenium(column_button[-1])
                self.click(sel_column_button)
            else:
                self.log_error("SearchBrowse - Column: couldn't find tab buttons in the columns folder")

        # Comparison layers, tried in order. The second one is only used when the first
        # finds no caption on screen, so columns that already match keep the same result.
        layers = [
            lambda text: text.lower().replace(" ", ""),
            lambda text: text.lower().replace(" ", "").replace("*", ""),
        ]

        # Decide once, per informed column, which layer finds it on screen. The same layer
        # is used to uncheck and to check, so an already checked column is not toggled twice.
        visible_checkboxes = [x for x in tmenupopup().select(checkbox_term) if x.attrs and 'hidden' not in x.attrs]
        visible_captions = [x.attrs["caption"] for x in visible_checkboxes]

        item_layers = {}
        for item in search_column_items:
            item_layers[item] = next(
                (layer for layer in layers
                 if any(layer(caption) == layer(item) for caption in visible_captions)),
                None
            )

        # Uncheck all checkbox inputs
        checkbox_selected = tmenupopup().select(checkbox_term)

        # Checkbox filtered if is checked, not hidden, and will be searched
        checkbox_selected = list(filter(
            lambda x: x.attrs and 'checked' in x.attrs and 'hidden' not in x.attrs, checkbox_selected)
        )
        
        for checkbox in checkbox_selected:
            caption = checkbox.attrs["caption"]
            matched = [item for item in search_column_items
                       if item_layers[item] and item_layers[item](item) == item_layers[item](caption)]
            if not matched:
                self.send_action(action=self.click, element=lambda: self.soup_to_selenium(checkbox), click_type=3)
            else:
                search_column_items = [item for item in search_column_items if item not in matched]

        # Check checkbox inputs
        spans = tmenupopup().select(checkbox_term)
        spans = list(filter(lambda x: x.attrs and 'hidden' not in x.attrs, spans))

        for item in search_column_items:
            layer = item_layers[item]
            span = next(iter(list(filter(lambda x: x.attrs and layer and layer(x.attrs['caption']) == layer(item), spans))), None)
            if not span:
                self.log_error(f"Couldn't search the column: {item} on screen.")
            
            self.send_action(action=self.click, element=lambda: self.soup_to_selenium(span), click_type=3)

    def fill_search_browse(self, term: str, search_elements: tuple[Tag, Tag, Tag]) -> bool:
        """
        [Internal]

        Fills the browse search input and triggers the search action.
        Sends ENTER only when the input is successfully filled.

        :param term: Search term.
        :type term: str
        :param search_elements: Search elements tuple (key, input, icon).
        :type search_elements: tuple[Tag, Tag, Tag]

        :return: True when method flow finishes.
        :rtype: bool

        Usage:

        >>> #Preparing the tuple:
        >>> search_elements = self.get_search_browse_elements("Products")
        >>> # Calling the method:
        >>> self.fill_search_browse("D MG 01", search_elements)
        """
        self.wait_blocker()

        sel_browse_input = lambda: self.driver.find_element(By.XPATH, xpath_soup(search_elements[1]))
        sel_browse_icon = lambda: self.driver.find_element(By.XPATH, xpath_soup(search_elements[2]))
        sel_browse_input_filled = False

        if self.webapp_shadowroot():
            input_lenght = ''
            endtime = time.time() + self.config.time_out
            while time.time() < endtime and not input_lenght:
                try:
                    input_lenght = self.driver.execute_script('return arguments[0]._maxLength', sel_browse_input())
                except:
                    pass

            if len(term.strip()) > input_lenght:
                self.log_error(f"Browse term length exceeded input lenght: {input_lenght}")

        current_value = self.get_element_value(sel_browse_input())

        endtime = time.time() + self.config.time_out
        while (time.time() < endtime and current_value.rstrip() != term.strip()):
            try:
                self.wait_blocker()
                logger().info(f'Filling: {term}')
                self.wait_until_to( expected_condition = "element_to_be_clickable", element = search_elements[2], locator = By.XPATH, timeout=True)
                self.click(sel_browse_input())
                self.set_element_focus(sel_browse_input())
                self.send_keys(sel_browse_input(), Keys.DELETE)
                self.wait_until_to( expected_condition = "element_to_be_clickable", element = search_elements[1], locator = By.XPATH, timeout=True)
                sel_browse_input().clear() if not self.webapp_shadowroot() else self.find_child_element('input', sel_browse_input())[0].clear
                self.set_element_focus(sel_browse_input())
                self.wait_until_to( expected_condition = "element_to_be_clickable", element = search_elements[1], locator = By.XPATH, timeout=True)
                sel_browse_input().send_keys(term.strip())
                current_value = self.get_element_value(sel_browse_input())
                time.sleep(1)
                sel_browse_input_filled = True
            except StaleElementReferenceException:
                    self.get_search_browse_elements()
            except:
                pass
        if current_value.rstrip() != term.strip():
            self.log_error(
                f"Couldn't fill browse search input. expected='{term.strip()}' current='{current_value.rstrip()}'"
            )
        if sel_browse_input_filled:
            self.send_keys(sel_browse_input(), Keys.ENTER)
        self.wait_blocker()
        # ensure click on search icon
        self.double_click(sel_browse_icon(), click_type=enum.ClickType.JS)
        time.sleep(0.5)
        self.double_click(sel_browse_icon(), click_type=enum.ClickType.JS)
        return True


    def search_browse_key_input_value(self, browse_input ):
        """
        [Internal]

        Get the search browse input value
        """
        self.get_current_DOM()
        input_value = self.soup_to_selenium(browse_input).get_attribute('value')
        self.driver.switch_to.default_content()
        return input_value

    def wait_blocker(self):
        """
        [Internal]

        Waits until the container on screen is unblocked.

        Waits up to ``self.config.time_out`` seconds. The blocked container filtering
        (``filter_blocked_containers``) is always disabled while looking for the blocker
        container, so a container flagged as ``blocked`` can actually be returned. The
        previous value is always restored before leaving the method.

        :return: True when there is no container on screen or when the container is
         unblocked. False when the container is still blocked after the timeout or when
         an exception interrupts the wait.
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> self.wait_blocker()
        """

        logger().debug("Waiting for container to be unblocked...")

        twebview = True if self.config.poui_login else False
        success = False

        # Real-time and timeout control
        endtime = time.time() + self.config.time_out
        start_time = time.time()

        # Variables to disable and enable the blocked containers filter
        filter_blocked_containers = self.filter_blocked_containers
        self.filter_blocked_containers = False

        # Lambdas functions
        container_is_blocked = lambda container: container.get_property('blocked') if container and hasattr(container, 'get_property') else None
        blocker_container = lambda: self.blocker_containers(self.get_current_DOM(twebview=twebview))

        try:
            while (time.time() < endtime and not success):

                blocker_container_soup = blocker_container()

                if not blocker_container_soup:
                    self.blocker = None
                    logger().debug('No container found!')
                    return True

                blocker_container_sel = self.soup_to_selenium(blocker_container_soup)

                if container_is_blocked(blocker_container_sel):
                    time.sleep(1)
                    continue

                self.blocker = None
                success = True

            elapsed_time = time.time() - start_time

            if not success:
                log_message = f"Container still blocked after {elapsed_time:.2f}s."
                self.check_blocked_container(blocker_container_soup)
            else:
                log_message = f"Container unblocked after {elapsed_time:.2f}s."

            logger().debug(log_message)

            return success

        except Exception as e:
            logger().debug(f"Error while waiting for the container to unlock: {e}")
            return False

        finally:
            self.filter_blocked_containers = filter_blocked_containers

    def blocker_containers(self, soup):
        """
        Return The container index by z-index and filter if it is displayed

        :param soup: soup object
        :return: The container index by z-index and filter if it is displayed
        """

        try:
            containers = self.zindex_sort(soup.select(self.containers_selectors["BlockerContainers"]), True)

            if containers:
                containers_filtered = list(filter(lambda x: self.element_is_displayed(x), containers))
                if containers_filtered:
                    return next(iter(containers_filtered), None)
                else:
                    return None
            else:
                return None

        except AttributeError as e:
            logger().exception(f"Warning: wait_blocker > blocker_containers Exeception (AttributeError)\n {str(e)}")
        except Exception as e:
            logger().exception(f"Warning: wait_blocker > blocker_containers Exeception {str(e)}")

    def check_blocked_container(self, blocker_container_soup):
        """
        [Internal]

        Identifies the container that was still blocked when ``wait_blocker`` gave up.

        Logs the container identification and stores it in ``self.blocker``, so
        ``log_error`` can append it to the failure message. Attributes that don't exist
        are logged as empty.

        :param blocker_container_soup: The last blocker container captured by wait_blocker.
        :type blocker_container_soup: BeautifulSoup object

        Usage:

        >>> # Calling the method:
        >>> self.check_blocked_container(blocker_container_soup)
        """

        try:
            attrs = getattr(blocker_container_soup, 'attrs', {}) or {}

            container_id = attrs.get('id', '')
            container_title = attrs.get('title', '')
            container_tag_name = getattr(blocker_container_soup, 'name', '') or ''

            blocker_container_info = (f"id = '{container_id}' / title = '{container_title}' "
                                      f"/ tag name = '{container_tag_name}'")

            logger().debug(f"Container blocked infos: {blocker_container_info}")

            self.blocker = blocker_container_info

        except Exception as e:
            logger().debug(f"Couldn't get the blocked container infos: {e}")

    def get_panel_name_index(self, panel_name):
        """
        [Internal]

        Gets the index of search box element based on the panel name associated with it.

        :param panel_name:
        :type panel_name:

        :return: The index of the search box starting with 0
        :rtype: int

        Usage:

        >>> # Calling the method:
        >>> index = self.get_panel_name_index("Products")
        """
        soup = self.get_current_DOM()
        panels = soup.select(".tmodaldialog > .tpanelcss > .tpanelcss")
        tsays = list(map(lambda x: x.select(".tsay"), panels))
        label = next(iter(list(filter(lambda x: x.text.lower() == panel_name.lower(), tsays)), None))
        return tsays.index(label)

    def search_element_position(self, field, position=1, input_field=True, direction=None, input_selector=''):
        """
        [Internal]
        Usage:
        >>> # Calling the method
        >>> self.search_element_position(field)
        """

        endtime = (time.time() + self.config.time_out)
        label = None
        elem = []
        active_tab = []

        if input_selector:
            term = input_selector
        else:
            term = ".dict-tget, .dict-tcombobox, .dict-tmultiget"

        label_term = ".dict-tsay, label, wa-button"


        position-=1

        if not input_field:
            term=".tsay, .dict-tsay"

        try:
            while( time.time() < endtime and not label ):
                container = self.get_current_container()
                regex = r"(<[^>]*>)?([\?\*\.\:]+)?"
                labels = container.select(label_term)
                labels_displayed = list(filter(lambda x: self.element_is_displayed(x) ,labels))
                view_filtred = list(filter(lambda x: re.search(r"^{}([^a-zA-Z0-9]+)?$".format(re.escape(field)),x.text, re.IGNORECASE) ,labels_displayed))

                if self.webapp_shadowroot():
                    if not view_filtred:
                        field =  re.sub(regex, '', field).lower().strip()
                        view_filtred = list(filter(lambda x: x.get('caption') and re.sub(regex, '', x['caption']).lower().strip().startswith(field) ,labels))
                        if len(view_filtred) > 1:
                            view_filtred = list(filter(lambda x: x.get('caption') and re.sub(regex, '', x['caption']).lower().strip() == (field) ,labels))
                    labels_list_filtered = list(filter(lambda x: 'th' not in self.element_name(x.parent) , view_filtred))
                else:
                    labels_list_filtered = list(filter(lambda x: 'th' not in self.element_name(x.parent.parent) , view_filtred))

                labels_list_filtered = list(filter(lambda x: self.element_is_displayed(x), labels_list_filtered))
                
                if labels_list_filtered and len(labels_list_filtered) -1 >= position:
                    label = labels_list_filtered[position]

            if not label:
                self.log_error(f"Label: '{field}'' wasn't found.")

            self.wait_until_to( expected_condition = "element_to_be_clickable", element = label, locator = By.XPATH, timeout=True)

            if len(self.get_current_DOM().select(container['id'])) == 1:
                container_size = self.get_element_size(container['id'])
            else:
                container_size = self.get_element_size(element=self.soup_to_selenium(container))

            # The safe values add to postion of element
            width_safe, height_safe = self.width_height(container_size)

            label_s  = lambda:self.soup_to_selenium(label)
            if self.webapp_shadowroot():
                xy_label = lambda: label_s().location
            else:
                xy_label = lambda: self.driver.execute_script('return arguments[0].getPosition()', label_s())

            if input_field:
                active_tab = self.filter_active_tabs(container)

                if active_tab :
                    active_childs = list(filter(lambda x: 'active' in x.attrs , active_tab.find_all_next('wa-tab-page'))) if active_tab else None
                    if active_childs:
                        if len(active_childs) == 0 and active_tab and active_tab.name == 'wa-panel':
                           active_childs = [active_tab]
                        labels_in_tab = next(iter(active_childs), None)
                        if labels_in_tab != None and labels_in_tab.contents != None:
                            label_class = list(filter(lambda x: x.get('class')[0] == 'dict-tsay' , labels_in_tab.contents))
                            if label_class:
                                if len(label_class) > 0:
                                    is_label_in_tab = list(filter(lambda x: x.get('caption') and re.sub(regex, '', x['caption']).lower().strip() == (field) ,labels_in_tab))
                                    label_tab = len(is_label_in_tab) > 0
                                else:
                                    label_tab = True
                            else:
                                label_tab = True
                        if active_childs and label_tab:
                            active_tab = next(iter(active_childs), None)
                            active_tab_labels = active_tab.select(label_term)
                            filtered_labels = list(filter(lambda x: re.search(r"^{}([^a-zA-Z0-9]+)?$".format(re.escape(field)),x.text) ,active_tab_labels))
                            if not filtered_labels:
                                filtered_labels = list(filter(lambda x: x.get('caption') and re.sub(regex, '', x['caption']).lower().strip().startswith(field) ,active_tab_labels))
                                if len(filtered_labels) > 1:
                                    filtered_labels = list(filter(lambda x: x.get('caption') and re.sub(regex, '', x['caption']).lower().strip() == (field) ,active_tab_labels))
                            if not filtered_labels:
                                active_tab = None


            list_in_range = self.web_scrap(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR) if not active_tab else active_tab.select(term)
            list_in_range = list(filter(lambda x: self.element_is_displayed(x), list_in_range))
            if self.search_stack('SetValue') and list_in_range:
                list_in_range = self.filter_not_read_only(list_in_range)

            if not input_field:
                if self.webapp_shadowroot():
                    list_in_range = list(filter(lambda x: x.previousSibling and field.strip().lower() == re.sub(regex, '', x.previousSibling.get('caption')).strip().lower(), list_in_range))
                else:
                    list_in_range = list(filter(lambda x: field.strip().lower() != x.text.strip().lower(), list_in_range))

            position_list = list(map(lambda x:(x[0], self.get_position_from_bs_element(x[1])), enumerate(list_in_range)))
            position_list = self.filter_by_direction(xy_label(), width_safe, height_safe, position_list, direction)
            distance      = self.get_distance_by_direction(xy_label(), position_list, direction)
            if distance:
                elem          = min(distance, key = lambda x: abs(x[1]))
                elem          = list_in_range[elem[0]]

            if not elem:
                self.log_error(f"Label '{field}' wasn't found")
            return elem

        except AssertionError as error:
            raise error
        except Exception as error:
            logger().exception(str(error))


    def filter_not_read_only(self, list_objects):
        '''
        [Internal]

        Return: Objects List not read only
        '''
        list_objects = list(filter(lambda x: not self.soup_to_selenium(x).get_attribute("readonly"), list_objects))
        list_objects = list(filter(lambda x: 'readonly' not in self.soup_to_selenium(x).get_attribute("class") or 'readonly focus' in self.soup_to_selenium(x).get_attribute("class"), list_objects))
        return list_objects


    def find_active_parents(self, bs4_element):
        active_parents = []
        if bs4_element.parents:
            active_parents = list(filter(lambda x: x.get('active') == '', bs4_element.parents))
        return next(iter(active_parents), None)


    def width_height(self, container_size):

        if not self.range_multiplier:
            width_safe  = (container_size['width']  * 0.015)
            height_safe = (container_size['height'] * 0.01)
        elif self.range_multiplier == 1:
            width_safe  = (container_size['width']  * 0.03)
            height_safe = (container_size['height'] * 0.02)
        else:
            width_safe  = (container_size['width']  * (0.015 * self.range_multiplier))
            height_safe = (container_size['height'] * (0.01 * self.range_multiplier))

        return (width_safe, height_safe)


    def get_position_from_bs_element(self,element):
        """
        [Internal]

        """
        selenium_element = self.soup_to_selenium(element)
        if self.webapp_shadowroot():
            position = selenium_element.location
        else:
            position = self.driver.execute_script('return arguments[0].getPosition()', selenium_element)
        return position

    def get_distance(self,label_pos,element_pos):
        """
        [Internal]

        Calculates the Euclidean distance between two screen positions.

        :param label_pos: Position of the label element (dict with 'x' and 'y' keys).
        :type label_pos: dict
        :param element_pos: Position of the input element (dict with 'x' and 'y' keys).
        :type element_pos: dict

        :return: Euclidean distance between the two positions.
        :rtype: float
        """
        return sqrt((pow(element_pos['x'] - label_pos['x'], 2)) + pow(element_pos['y'] - label_pos['y'],2))

    def get_element_size(self, id=None, element=None):
        """
        [Internal]

        Returns the height and width of an element.

        :param id: The HTML id of the element to measure. - **Default:** None
        :type id: str
        :param element: A Selenium element object to measure. Used when id is not provided. - **Default:** None
        :type element: Selenium object

        :return: Dictionary with 'height' and 'width' keys.
        :rtype: dict
        """
        if id:
            script = f'return document.getElementById("{id}").offsetHeight;'
            height = self.driver.execute_script(script)
            script = f'return document.getElementById("{id}").offsetWidth;'
            width  = self.driver.execute_script(script)
        else:
            height = self.driver.execute_script('return arguments[0].offsetHeight', element)
            width = self.driver.execute_script('return arguments[0].offsetWidth', element)

        return {'height': height, 'width':width}

    def get_distance_x(self, x_label, x_element):
        """
        [Internal]

        Calculates the horizontal distance between a label and an element.

        :param x_label: Position dict of the label (with 'x' key).
        :type x_label: dict
        :param x_element: Position dict of the element (with 'x' key).
        :type x_element: dict

        :return: Horizontal distance (element.x - label.x).
        :rtype: float
        """

        return (x_element['x'] - x_label['x'])

    def get_distance_y(self, y_label, y_element):
        """
        [Internal]

        Calculates the vertical distance between a label and an element.

        :param y_label: Position dict of the label (with 'y' key).
        :type y_label: dict
        :param y_element: Position dict of the element (with 'y' key).
        :type y_element: dict

        :return: Vertical distance (element.y - label.y).
        :rtype: float
        """

        return (y_element['y'] - y_label['y'])

    def filter_by_direction(self, xy_label, width_safe, height_safe, position_list, direction=None):
        """
        [Internal]

        """

        if not direction:

            return list(filter(lambda xy_elem: (
                        xy_elem[1]['y'] + width_safe >= xy_label['y'] and xy_elem[1]['x'] + height_safe >= xy_label['x']),
                        position_list))

        elif direction.lower() == 'right':
            return list(filter(
                lambda xy_elem: (xy_elem[1]['x'] > xy_label['x']) and (xy_elem[1]['y'] >= xy_label['y'] - height_safe and xy_elem[1]['y'] <= xy_label[
                    'y'] + height_safe), position_list))

        elif direction.lower() == 'down':
            return list(filter(
                lambda xy_elem: (xy_elem[1]['y'] > xy_label['y']) and (xy_elem[1]['x'] + width_safe >= xy_label['x'] and
                               xy_elem[1]['x'] - width_safe <= xy_label['x']), position_list))

        elif direction.lower() == 'left':
            return list(filter(
                lambda xy_elem: (xy_elem[1]['x'] + width_safe <= xy_label['x']) and
                                (xy_elem[1]['y'] + height_safe  >= xy_label['y']), position_list))



    def get_distance_by_direction(self, xy_label, position_list, direction=None):

        if not direction:
            get_distance = self.get_distance

        elif direction.lower() == 'right' or direction.lower() == 'left':
            get_distance = self.get_distance_x

        elif direction.lower() == 'down':
            get_distance = self.get_distance_y

        return list(map(lambda x: (x[0], get_distance(xy_label, x[1])), position_list))

    def SetValue(self, field, value, grid=False, grid_number=1, ignore_case=True, row=None, name_attr=False, position = 1, check_value=None, grid_memo_field=False, range_multiplier=None, direction=None, duplicate_fields=[]):
        """
        Sets value of an input element.

        .. note::
            Attention on the grid use the field mask.

        :param field: The field name or label to receive the value
        :type field: str
        :param value: The value to be inputted on the element.
        :type value: str or bool
        :param grid: Boolean if this is a grid field or not. - **Default:** False
        :type grid: bool
        :param grid_number: Grid number of which grid should be inputted when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int
        :param ignore_case: Boolean if case should be ignored or not. - **Default:** True
        :type ignore_case: bool
        :param check_value: Boolean if the value must be checked after input. - **Default:** True
        :type check_value: bool
        :param row: Row number that will be filled
        :type row: int
        :param name_attr: Boolean if search by Name attribute must be forced. - **Default:** False
        :type name_attr: bool
        :param position: Position should be used to select a specific element when there is more than one of the same.
        :type position: int
        :param grid_memo_field: Boolean if this is a memo grid field. - **Default:** False
        :type grid_memo_field: bool
        :param range_multiplier: Integer value that refers to the distance of the label from the input object. The safe value must be between 1 to 10.
        :type range_multiplier: int
        :param direction: Desired direction to search for the element from a label, currently accepts right and down.
        :type direction: str

        Usage:

        >>> # Calling method to input value on a field:
        >>> oHelper.SetValue("A1_COD", "000001")
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field from a label text and looking an input field for a specific direction:
        >>> oHelper.SetValue("Codigo", "000001", direction='right')
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field that is a grid:
        >>> oHelper.SetValue("Client", "000001", grid=True)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to checkbox value on a field that is a grid:
        >>> oHelper.SetValue('Confirmado?', True, grid=True)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to checkbox value on a field that isn't a grid:
        >>> oHelper.SetValue('', True, name_attr=True, position=1)
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field that is on the second grid of the screen:
        >>> oHelper.SetValue("Order", "000001", grid=True, grid_number=2)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field that is a grid *Will not attempt to verify the entered value. Run only once.* :
        >>> oHelper.SetValue("Order", "000001", grid=True, grid_number=2, check_value = False)
        >>> oHelper.LoadGrid()
        >>> # Calling method to input value in cases that have duplicate fields:
        >>> oHelper.SetValue('Tipo Entrada' , '073', grid=True, grid_number=2, name_attr=True)
        >>> self.oHelper.SetValue('Tipo Entrada' , '073', grid=True, grid_number=2, name_attr=True, duplicate_fields=['tipo entrada', 10])
        >>> oHelper.LoadGrid()
        """

        check_value = self.check_value(check_value)

        if grid_memo_field:
            self.grid_memo_field = True

        if range_multiplier:
            self.range_multiplier = range_multiplier

        if grid:
            self.input_grid_appender(field, value, grid_number - 1, row = row, check_value = check_value, duplicate_fields=duplicate_fields, position=position, ignore_case=ignore_case)
        elif isinstance(value, bool):
            self.click_check_radio_button(field, value, name_attr, position, direction)
        else:
            self.input_value(field, value, ignore_case, name_attr, position, check_value, direction)

    def check_value(self, check_value):

        if check_value != None:
            check_value = check_value
        elif self.config.check_value != None:
            check_value = self.config.check_value
        else:
            check_value = True

        return check_value

    def input_value(self, field, value, ignore_case=True, name_attr=False, position=1, check_value=True, direction=None):
        """
        [Internal]

        Sets value of an input element.
        Returns True if succeeded, False if it failed.

        :param field: The field name or label to receive the value
        :type field: str
        :param value: The value to be set on the field
        :type value: str
        :param ignore_case: Boolean if case should be ignored or not. - **Default:** True
        :type ignore_case: bool
        :param name_attr: Boolean if search by Name attribute must be forced. - **Default:** False
        :type name_attr: bool
        :param check_value: Boolean if the value must be checked after input. - **Default:** True
        :type check_value: bool
        :returns: True if succeeded, False if it failed.
        :rtype: bool

        Usage:

        >>> # Calling the method
        >>> self.input_value("A1_COD", "000001")
        """

        self.wait_blocker()

        field = re.sub(r"([\s\?:\*\.]+)?$", "", field).strip()

        main_element = None

        if name_attr:
            self.wait_element(term=f"[name$='{field}']", scrap_type=enum.ScrapType.CSS_SELECTOR)
        else:
            self.wait_element(field)

        success = False
        try_counter = 0
        endtime = time.time() + self.config.time_out

        while(time.time() < endtime and not success):

            logger().info(f"Looking for element: {field}")

            element = self.get_field(field, name_attr, position, direction=direction)

            if self.last_wa_tab_view_input_id != self.current_wa_tab_view_id() and self.check_element_tab_view(element=element):
                self.last_wa_tab_view_input_id = self.current_wa_tab_view_id()

            if element:
                input_field = lambda : self.soup_to_selenium(element)
                self.scroll_to_element(input_field())
                logger().info(f"Element: {field} Found!")

            logger().info(f"Filling element: {field}")

            if not element:
                continue

            blocked_container = element.find_parent(
                lambda tag: (
                    tag.name == 'wa-dialog'
                    or ('class' in tag.attrs and ('tmodaldialog' in tag['class'] or 'ui-dialog' in tag['class']))
                ) if hasattr(tag, 'attrs') else False
            )

            container_is_blocked = hasattr(blocked_container, 'attrs') and 'blocked' in blocked_container.attrs

            if container_is_blocked:
                logger().info(f"Container blocked! Element is displayed?: {self.element_is_displayed(element)}")

            if not container_is_blocked and not self.element_is_displayed(element):
                continue

            main_element = element
            multiget = "dict-tmultiget"

            if multiget in element.attrs['class'] if element.get('class') else None:
                textarea = next(iter(self.execute_js_selector('textarea', self.soup_to_selenium(element))), None)
                if not textarea:
                    input_field = lambda : self.soup_to_selenium(element)
                else:
                    input_field = lambda : textarea
            else:
                input_field = lambda : self.soup_to_selenium(element)

            if input_field:
                valtype=''

                if 'type' in element.attrs:
                    valtype = self.value_type(element.attrs["type"])

                unmasked_value = self.remove_mask(value, valtype, input_field())
                main_value = unmasked_value if value != unmasked_value and self.check_mask(input_field()) else value

                if self.check_combobox(element):
                    interface_value = self.return_selected_combo_value(element)
                else:
                    interface_value = self.get_web_value(input_field())

                current_value = interface_value.strip()
                get_max_lenght = lambda: self.driver.execute_script('return arguments[0]._maxLength', input_field())
                interface_value_size = get_max_lenght() if input_field().tag_name != 'textarea' else len(value) + 1
                user_value_size = len(value)

                if valtype == 'D' and user_value_size > interface_value_size:
                    main_value_bkp = main_value
                    main_value = value[0:6] + value[8:10]

                if self.element_name(element) == "input":
                    valtype = self.value_type(element.attrs["type"])

                self.scroll_to_element(input_field())

                try:
                    #Action for Combobox elements
                    if self.check_combobox(element):
                        self.set_element_focus(input_field())
                        main_element = element.parent
                        self.try_element_to_be_clickable(main_element)
                        if main_value == '':
                           self.select_combo(element, main_value, index=True, by_click=True)
                        else:
                            self.select_combo(element, main_value, by_click=True)

                        current_value = self.return_selected_combo_value(element).strip()
                    #Action for Input elements
                    else:
                        self.wait_until_to( expected_condition = "visibility_of", element = input_field, timeout=True)
                        self.wait_until_to( expected_condition = "element_to_be_clickable", element = element, locator = By.XPATH, timeout=True)
                        self.double_click(input_field())

                        #if Character input
                        if valtype != 'N':
                            self.set_element_focus(input_field())
                            self.wait_until_to( expected_condition = "element_to_be_clickable", element = element, locator = By.XPATH, timeout=True)
                            ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.HOME).key_up(Keys.CONTROL).perform()
                            ActionChains(self.driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                                Keys.END).key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()
                            time.sleep(0.1)
                            if main_value == '':
                                ActionChains(self.driver).move_to_element(input_field()).send_keys(" ").perform()
                            else:
                                self.wait_blocker()
                                self.wait_until_to( expected_condition = "element_to_be_clickable", element = element, locator = By.XPATH, timeout=True)
                                ActionChains(self.driver).move_to_element(input_field()).send_keys(main_value).perform()
                                if valtype == 'D' and user_value_size > interface_value_size:
                                    main_value = main_value_bkp
                        #if Number input
                        else:
                            tries = 0
                            try_counter = 1
                            while(tries < 3):
                                self.click(input_field(), enum.ClickType.SELENIUM)
                                self.set_element_focus(input_field())
                                self.wait_until_to( expected_condition = "element_to_be_clickable", element = element, locator = By.XPATH, timeout=True)
                                self.try_send_keys(input_field, main_value, try_counter)
                                current_number_value = self.get_web_value(input_field())
                                if re.sub(r'[\s,\.:]', '', self.remove_mask(current_number_value, valtype)).strip() == re.sub(r'[\s,\.:]', '', main_value).strip():
                                    break
                                tries += 1
                                try_counter += 1


                        if self.check_mask(input_field()):
                            current_value = self.remove_mask(self.get_web_value(input_field()).strip(), valtype)
                            if re.findall(r"\s", current_value):
                                current_value = re.sub(r"\s", "", current_value)
                        else:
                            current_value = self.get_web_value(input_field()).strip()

                        if current_value != "" and current_value.encode('latin-1', 'ignore'):
                            logger().info(f"Current field value: {current_value}")

                        if user_value_size < interface_value_size and self.is_active_element(input_field()):
                            self.send_keys(input_field(), Keys.ENTER)

                        if not check_value:
                            return

                    if self.check_combobox(element):
                        current_value = current_value[0:len(str(value))]

                    if re.match(r"^●+$", current_value):
                        success = len(current_value) == len(str(value).strip())
                    elif ignore_case:
                        replace = r'[\s,\.:]'
                        success = re.sub(replace, '', current_value).lower() == re.sub(replace, '', main_value).lower()
                    else:
                        success = current_value == main_value.replace(",", "").strip()
                except:
                    continue

        if "disabled" in element.attrs:
            self.log_error(self.create_message(['', field],enum.MessageType.DISABLED))

        if not success:
            self.log_error(f"Could not input value {value} in field {field}")
        else:
            self.wait_until_to( expected_condition = "element_to_be_clickable", element = main_element, locator = By.XPATH )

    def check_element_tab_view(self, element):
        """
        [Internal]
        """

        element_tab_view = element.find_parent('wa-tab-view')
        if element_tab_view:
            if len(element_tab_view) == 1:
                element_tab_view = next(iter(element_tab_view))
            
            if hasattr(element_tab_view, "attrs"):
                element_tab_view_id = element_tab_view.attrs['id']
                return element_tab_view_id == self.current_wa_tab_view_id()
    
    def current_wa_tab_view_id(self):
        """
        [Internal]
        """

        selector = "wa-tab-view"

        wa_tab_view = self.get_container_selector(selector=selector)

        if isinstance(wa_tab_view, list) and len(wa_tab_view) == 1:
            wa_tab_view = next(iter(wa_tab_view))
        
        return wa_tab_view.attrs['id'] if hasattr(wa_tab_view, "attrs") else None

    def check_combobox(self, element):
        """

        :param element:
        :return: Return True if the field is a combobox
        """

        if self.webapp_shadowroot():
            attr_class = 'dict-tcombobox'
        else:
            attr_class = 'tcombobox'

        return ((hasattr(element, "attrs") and "class" in element.attrs and attr_class in element.attrs["class"]) or
                (hasattr(element.find_parent(), "attrs") and "class" in element.find_parent().attrs and attr_class in
                 element.find_parent().attrs["class"]))

    def value_type(self, field_type):

        if field_type == 'string':
            return_type = 'C'
        elif field_type == 'number':
            return_type = 'N'
        elif field_type == 'date':
            return_type = 'D'

        return return_type

    def get_field(self, field, name_attr=False, position=1, input_field=True, direction=None):
        """
        [Internal]

        This method decides if field would be found by either it's name or by it's label.
        Internal method of input_value and CheckResult.

        :param field: Field name or field label to be searched
        :type field: str
        :param name_attr: Boolean if search by Name attribute must be forced. - **Default:** False
        :type name_attr: bool

        :return: Field element
        :rtype: Beautiful Soup object

        Usage:

        >>> # Calling the method:
        >>> element1 = self.get_field("A1_COD")
        >>> element2 = self.get_field("Product")
        """
        endtime = time.time() + self.config.time_out
        element =  None
        try_containers_blocked = False

        if re.match(r"\w+(_)", field) or name_attr:
            position -= 1

        while(not element):
            if re.match(r"\w+(_)", field) or name_attr:
                element_list = self.web_scrap(f"[name$='{field}']", scrap_type=enum.ScrapType.CSS_SELECTOR)
                if element_list and len(element_list) -1 >= position:
                    element = element_list[position]
            else:
                if self.webapp_shadowroot():
                    element = self.web_scrap(field, scrap_type=enum.ScrapType.TEXT, label=True, input_field=input_field, direction=direction, position=position)
                else:
                    element = next(iter(self.web_scrap(field, scrap_type=enum.ScrapType.TEXT, label=True, input_field=input_field, direction=direction, position=position)), None)

            if element:
                if try_containers_blocked:
                    logger().debug("Element found without blocked-container filtering.")
                break
            
            if time.time() > endtime and not try_containers_blocked:
                self.filter_blocked_containers = False
                try_containers_blocked = True
            
            elif time.time() > endtime and try_containers_blocked:
                break

        self.filter_blocked_containers = True

        if element:
            if not self.webapp_shadowroot():
                element_children = next((x for x in element.contents if self.element_name(x) in ["input", "select"]), None)
            else:
                element_children = None
            return element_children if element_children is not None else element
        else:
            self.log_error("Element wasn't found.")


    def get_web_value(self, element):
        """
        [Internal]

        Gets the current value or text of element.

        :param element: The element to get value or text from
        :type element: Selenium object

        :return: The value or text of passed element
        :rtype: str

        Usage:

        >>> # Calling the method:
        >>> current_value = self.get_web_value(selenium_field_element)
        """

        web_value = None

        if element.tag_name == "div":
            element_children = element.find_element(By.CSS_SELECTOR, "div > * ")
            if element_children is not None:
                element = element_children

        if element.tag_name == "label" or element.tag_name == "wa-text-view":
            web_value = element.get_attribute("text")
            if not web_value:
                web_value = element.text.strip()
        elif element.tag_name == "select" or element.tag_name == "wa-combobox":
            if self.webapp_shadowroot():
                is_selected = next(iter(list(filter(lambda x: x.is_selected(), self.execute_js_selector('option', element)))), None)
                if is_selected:
                    web_value = is_selected.text
            else:
                current_select = 0 if element.get_attribute('value') == '' else int(element.get_attribute('value'))
                selected_element = element.find_elements(By.CSS_SELECTOR, "option")[current_select]
                web_value = selected_element.text
        else:
            web_value = element.get_attribute("value")

        logger().debug(f"Current value: {web_value}")
        return web_value

    def CheckResult(self, field, user_value, grid=False, line=1, grid_number=1, name_attr=False, input_field=True,
                    direction=None, grid_memo_field=False, position=1, ignore_case=True):
        """
        Checks if a field has the value the user expects.

        :param field: The field or label of a field that must be checked.
        :type field: str
        :param user_value: The value that the field is expected to contain.
        :type user_value: str
        :param grid: Boolean if this is a grid field or not. - **Default:** False
        :type grid: bool
        :param line: Grid line that contains the column field to be checked.- **Default:** 1
        :type line: int
        :param grid_number: Grid number of which grid should be checked when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int
        :param name_attr: Boolean if search by Name attribute must be forced. - **Default:** False
        :type name_attr: bool
        :param input_field: False if the desired field is not an input type
        :type input_field: bool
        :param direction: Desired direction to search for the element, currently accepts right and down
        :type direction: str
        :param grid_memo_field: Boolean if this is a memo grid field. - **Default:** False
        :type grid_memo_field: bool

        Usage:

        >>> # Calling method to check a value of a field:
        >>> oHelper.CheckResult("A1_COD", "000001")
        >>> #-----------------------------------------
        >>> # Calling method to check a field that is on the second line of a grid:
        >>> oHelper.CheckResult("Client", "000001", grid=True, line=2)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to check a field that is on the second grid of the screen:
        >>> oHelper.CheckResult("Order", "000001", grid=True, line=1, grid_number=2)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Call method to check a field value that is not an input field and is on the right:
        >>> oHelper.CheckResult("Saldo Titulo", "100.000,00", input_field=False, direction='right')
        >>> oHelper.LoadGrid()

        """
        self.wait_blocker()

        if grid_memo_field:
            self.grid_memo_field = True
        if grid:
            self.check_grid_appender(line - 1, field, user_value, grid_number - 1, position, ignore_case)
        elif isinstance(user_value, bool):
            current_value = self.result_checkbox(field, user_value)
            self.log_result(field, user_value, current_value)
        else:
            endtime = time.time() + self.config.time_out
            current_value = ''
            while (time.time() < endtime and not current_value):
                field = re.sub(r"(\:*)(\?*)", "", field).strip()
                if name_attr:
                    self.wait_element(term=f"[name$='{field}']", scrap_type=enum.ScrapType.CSS_SELECTOR,
                                      position=position - 1)
                else:
                    self.wait_element(field, position=position - 1)

                element = self.get_field(field, name_attr=name_attr, input_field=input_field, direction=direction,
                                         position=position)
                if not element:
                    self.log_error(f"Couldn't find element: {field}")

                if self.webapp_shadowroot():
                    field_element = lambda : self.soup_to_selenium(element)
                else:
                    field_element = lambda: self.driver.find_element(By.XPATH, xpath_soup(element))

                self.set_element_focus(field_element())
                self.scroll_to_element(field_element())

                if self.get_web_value(field_element()):
                    current_value = self.get_web_value(field_element()).strip()

            logger().info(f"Value for Field {field} is: {current_value}")

            # Remove mask if present.
            if self.check_mask(field_element()):
                current_value = self.remove_mask(current_value).replace(',', '')
                user_value = self.remove_mask(user_value).replace(',', '')
            # If user value is string, Slice string to match user_value's length
            if type(current_value) is str:
                current_value = current_value[0:len(str(user_value))]

            self.log_result(field, user_value, current_value)

    def log_result(self, field, user_value, captured_value):
        """
        [Internal]

        Logs the result of comparison between user value and captured value.

        :param field: The field whose values would be compared
        :type field: str
        :param user_value: The value the user expects
        :type user_value: str
        :param captured_value: The value that was captured on the screen
        :type captured_value: str

        Usage:

        >>> # Calling the method:
        >>> self.log_result("A1_COD", "000001", "000001")
        """
        txtaux = ""
        message = ""

        if user_value != captured_value:
            message = self.create_message([txtaux, field, user_value, captured_value], enum.MessageType.INCORRECT)

        self.compare_field_values(field, user_value, captured_value, message)

    def GetValue(self, field, grid=False, line=1, grid_number=1, grid_memo_field=False, position=0):
        """
        Gets the current value or text of element.

        :param field: The field or label of a field that must be checked.
        :type field: str
        :param grid: Boolean if this is a grid field or not. - **Default:** False
        :type grid: bool
        :param line: Grid line that contains the column field to be checked.- **Default:** 1
        :type line: int
        :param grid_number: Grid number of which grid should be checked when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int
        :param grid_memo_field: Boolean if this is a memo grid field. - **Default:** False
        :type grid_memo_field: bool
        :param position: Position which duplicated element is located. - **Default:** 1
        :type position: int

        Usage:

        >>> # Calling the method:
        >>> current_value = oHelper.GetValue("A1_COD")
        """
        endtime = time.time() + self.config.time_out
        element = None
        x3_dictionaries = None

        if grid_memo_field:
            self.grid_memo_field = True

        if not grid:
            while ( (time.time() < endtime) and (not element) and (not hasattr(element, "name")) and (not hasattr(element, "parent"))):
                element = self.get_field(field)
                if ( hasattr(element, "name") and hasattr(element, "parent") ):
                    selenium_element = lambda: self.driver.find_element(By.XPATH, xpath_soup(element))
                    value = self.get_web_value(selenium_element())
        else:
            field_array = [line-1, field, "", grid_number-1, position, True]

            if re.match(r"\w+(_)", field_array[1]):
                x3_dictionaries = self.get_x3_dictionaries([field_array[1].strip()])
            value = self.check_grid(field_array, x3_dictionaries, get_value=True, position=position)

        logger().info(f"Current value: {value}")

        if ( not value ):
            self.log_error("GetValue element is none")

        return value


    def restart(self):
        """
        [Internal]

        Restarts the Protheus Webapp and fills the initial screens.

        Usage:

        >>> # Calling the method:
        >>> self.restart()
        """
        webdriver_exception = None

        server_environment = self.config.environment

        if self.config.appserver_service:
            try:
                self.sc_query(self.config.appserver_service)
            except Exception as err:
                logger().debug(f'sc_query exception: {err}')

        try:
            self.restart_browser()
        except WebDriverException as e:
            webdriver_exception = e

        # logger().debug('screenshot after restart driver_refresh.')
        # self.log.take_screenshot_log(self.driver, 'restart', stack_item=self.log.get_testcase_stack())
        if webdriver_exception:
            message = f"Wasn't possible execute Start() method: {next(iter(webdriver_exception.msg.split(':')), None)}"
            self.assertTrue(False, message)

        if self.config.coverage and self.config.initial_program != ''  and self.restart_counter < 3:
            self.open_url_coverage(url=self.config.url, initial_program=self.config.initial_program, environment=self.config.environment)

        try:
            self.driver.switch_to_alert().accept()
        except:
            pass

        if self.config.initial_program != ''  and self.restart_counter < 3:

            if not self.config.skip_environment and not self.config.coverage:
                self.program_screen(self.config.initial_program, environment=server_environment)

            if 'POUILogin' in self.config.json_data and self.config.json_data['POUILogin'] == True:
                self.config.poui_login = True

            if self.restart_tss:
                self.user_screen_tss()
                self.restart_tss = False
                return

            self.user_screen()
            self.environment_screen()

            self.close_screen_before_menu()

            if self.config.log_info_config:
                self.set_log_info_config() 
            else:
                from tir.technologies.core.events import emit
                emit('route.set_log_info')

            self.log.country = self.config.country
            self.log.execution_id = self.config.execution_id
            self.log.issue = self.config.issue


            if self.config.routine:
                from tir.technologies.core.events import emit
                # Flags stored on self.config (shared singleton) so PouiInternal can see them too.
                if self.config.routine_type == 'SetLateralMenu':
                    emit('route.set_lateral_menu', self.config.routine, save_input=False)
                    self.config._lateral_menu_set_by_restart = True
                elif self.config.routine_type == 'Program':
                    emit('route.set_program', self.config.routine)
                    self.config._program_set_by_restart = True

    def wait_user_screen(self, timeout=None):
        """
        [Internal]

        Waits for the login screen (user input field) to be displayed.

        The screen type (POUI or default) is decided by the config attribute
        ``poui_login``, the same criterion used by the login filling.

        :param timeout: Maximum time in seconds to wait for the login screen. **Default:** ``None`` (uses ``self.config.time_out``).
        :type timeout: float

        :return: True if the login screen was found before the timeout, False otherwise.
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> found = self.wait_user_screen(timeout=45.0)
        """

        term = "[name=cGetUser], [name=cUser]" if self.webapp_shadowroot() else "[name='cGetUser'] > input, [name=cUser]"
        element = None
        if timeout is None:
            timeout = self.config.time_out
        endtime = time.time() + timeout
        while time.time() < endtime and not element:

            if self.config.poui_login:
                soup = self.get_current_DOM(twebview=True)
                element = next(iter(soup.select(".po-page-login-info-field .po-input")), None)
            else:
                soup = self.get_current_DOM()
                element = next(iter(soup.select(term)), None)

        return element is not None

    def driver_refresh(self):
        """
        [Internal]

        Refresh the driver.

        Usage:

        >>> # Calling the method:
        >>> self.driver_refresh()
        """

        if self.config.appserver_service:
            try:
                self.sc_query(self.config.appserver_service)
            except Exception as err:
                logger().debug(f'sc_query exception: {err}')

        if self.config.smart_test or self.config.debug_log:
            logger().info("Driver Refresh")

        self.driver.refresh()

        if self.config.appserver_service:
            try:
                self.sc_query(self.config.appserver_service)
            except Exception as err:
                logger().debug(f'sc_query exception: {err}')

        self.wait_blocker()
        ActionChains(self.driver).key_down(Keys.CONTROL).send_keys(Keys.F5).key_up(Keys.CONTROL).perform()

    def Finish(self):
        """
        Exit the protheus Webapp.

        Usage:

        >>> # Calling the method.
        >>> oHelper.Finish()
        """
        element = None

        if self.config.coverage:
           self.get_coverage()
        else:
            endtime = time.time() + self.config.time_out
            while( time.time() < endtime and not element ):

                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys('q').key_up(Keys.CONTROL).perform()
                element = self.element_exists(self.language.finish, scrap_type=enum.ScrapType.MIXED, optional_term='wa-button, button, .thbutton', main_container='.tmodaldialog,.ui-dialog, wa-dialog, body')
                if element:
                    self.SetButton(self.language.finish)

                self.wait_element_timeout(term=self.language.finish, scrap_type=enum.ScrapType.MIXED, optional_term="wa-button, button, .thbutton", timeout=5, step=0.5, main_container=".tmodaldialog,.ui-dialog, wa-dialog, body")

            if not element:
                logger().warning("Warning method finish use driver.refresh. element not found")

    @count_time
    def get_coverage(self):
        
        timeout = 1800
        optional_term = "wa-button" if self.webapp_shadowroot() else "button, .thbutton"
        current_layers = 0
        coverage_finished = False
        element = None
        new_modal = False
        coverage_exceed_timeout = False
        start_program_term = '#selectStartProg'
        program_screen = None
            
        endtime = time.time() + timeout

        logger().debug("Starting coverage.")

        while not coverage_finished:

            if time.time() > endtime:

                if coverage_exceed_timeout:
                    logger().debug("Coverage exceed timeout.")
                    break
                
                logger().debug("Coverage exceed default timeout. adding more time.")
                endtime = time.time() + timeout
                coverage_exceed_timeout = True

            if not element:
                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys('q').key_up(Keys.CONTROL).perform()
                element = self.wait_element_timeout(term=self.language.finish, scrap_type=enum.ScrapType.MIXED,
                                                    optional_term=optional_term, timeout=5, step=1, main_container="body", check_error=False)
                if element:
                    current_layers = self.check_layers('wa-dialog')
                    self.SetButton(self.language.finish)

            if element and not new_modal:
                new_modal = current_layers + 1 == self.check_layers('wa-dialog')
                program_screen = self.wait_element_timeout(term=start_program_term,
                                                           scrap_type=enum.ScrapType.CSS_SELECTOR, timeout=5,
                                                           main_container=self.containers_selectors["AllContainers"],
                                                           check_error=False)
                logger().debug("Waiting for coverage to finish.")

            if new_modal:
                coverage_finished = current_layers >= self.check_layers('wa-dialog')

            if not new_modal and program_screen:
                logger().debug("Coverage Screen not found, finishing coverage.")
                coverage_finished = True

            if coverage_finished:
                logger().debug("Coverage finished.")
                
            time.sleep(1)


    def click_button_finish(self, click_counter=None):
        """
        [internal]

        This method is responsible for clicking on the Finish button.
        """
        button = None
        listButtons = []
        try:
            soup = self.get_current_DOM()
            listButtons = soup.select('button')
            button = next(iter(list(filter(lambda x: x.text == self.language.finish ,listButtons ))), None)
            if button:
                button_element = lambda : self.soup_to_selenium(button)
                self.scroll_to_element(button_element())
                self.set_element_focus(button_element())
                if self.click(button_element(), click_type=enum.ClickType(click_counter)):
                    return True
                else:
                    return False
        except Exception as e:
            logger().exception(f"Warning Finish method exception - {str(e)}")
            return False

    def LogOff(self):
        """
        Logs out of the Protheus Webapp.

        Usage:

        >>> # Calling the method.
        >>> oHelper.LogOff()
        """
        element = None

        if self.config.coverage:
            self.get_coverage()
        else:
            endtime = time.time() + self.config.time_out
            while( time.time() < endtime and not element ):

                ActionChains(self.driver).key_down(Keys.CONTROL).send_keys('q').key_up(Keys.CONTROL).perform()
                soup = self.get_current_DOM()
                element = soup.find_all(text=self.language.logOff)

                self.wait_element_timeout(term=self.language.logOff, scrap_type=enum.ScrapType.MIXED, optional_term=".tsay", timeout=5, step=0.5, main_container="body")

            if not element:
                logger().warning("Warning method finish use driver.refresh. element not found")

            self.driver_refresh() if not element else self.SetButton(self.language.logOff)

    def click_button_logoff(self, click_counter=None):
        """
        [internal]

        This method is responsible for clicking on the LogOff button.
        """
        button = None
        listButtons = []
        try:
            soup = self.get_current_DOM()
            listButtons = soup.select('button')
            button = next(iter(list(filter(lambda x: x.text == self.language.logOff ,listButtons ))), None)
            if button:
                button_element = lambda : self.soup_to_selenium(button)
                self.scroll_to_element(button_element())
                self.set_element_focus(button_element())
                if self.click(button_element(), click_type=enum.ClickType(click_counter)):
                    return True
                else:
                    return False
        except Exception as e:
            logger().exception(f"Warning Finish method exception - {str(e)}")
            return False

    def web_scrap(self, term, scrap_type=enum.ScrapType.TEXT, optional_term=None, label=False, main_container=None,
                      check_error=True, check_help=True, input_field=True, direction=None, position=1, twebview=False,
                      second_term=None, match_case=False):
        """
        [Internal]

        Returns a BeautifulSoup or selenium object list based on the search parameters.

        Does not support ScrapType.XPATH as scrap_type parameter value.

        :param term: The first search term. A text or a selector
        :type term: str
        :param scrap_type: The type of webscraping. - **Default:** enum.ScrapType.TEXT
        :type scrap_type: enum.ScrapType.
        :param optional_term: The second search term. A selector used in MIXED webscraping. - **Default:** None
        :type optional_term: str
        :param label: If the search is based on a label near the element. - **Default:** False
        :type label: bool
        :param main_container: The selector of a container element that has all other elements. - **Default:** None
        :type main_container: str
        :param position: Position which element is located. - **Default:** 1
        :type position: int

        :return: List of BeautifulSoup4 or Selenium elements based on search parameters.
        :rtype: List of BeautifulSoup4 or Selenium objects

        Usage:

        >>> #All buttons
        >>> buttons = self.web_scrap(term="button", scrap_type=enum.ScrapType.CSS_SELECTOR)
        >>> #----------------#
        >>> #Elements that contain the text "Example"
        >>> example_elements = self.web_scrap(term="Example")
        >>> #----------------#
        >>> #Elements with class "my_class" and text "my_text"
        >>> elements = self.web_scrap(term="my_text", scrap_type=ScrapType.MIXED, optional_term=".my_class")
        """

        self.twebview_context = twebview

        self.base_container = "wa-dialog" if self.webapp_shadowroot() else ".tmodaldialog"

        try:
            endtime = time.time() + self.config.time_out
            container =  None
            container_selector = ''
            while(time.time() < endtime and container is None):
                soup = self.get_current_DOM(twebview=twebview)

                if check_error:
                    self.search_for_errors(check_help)

                if self.config.log_file:
                    with open(f"{term + str(scrap_type) + str(optional_term) + str(label) + str(main_container) + str(random.randint(1, 101)) }.txt", "w") as text_file:
                        text_file.write(f" HTML CONTENT: {str(soup)}")

                container_selector = self.base_container
                if (main_container is not None):
                    container_selector = main_container

                containers = self.zindex_sort(list(filter(lambda x: self.element_is_displayed(x), soup.select(container_selector))), reverse=True)

                if container_selector == 'wa-text-view':
                    return self.filter_label_element(term, container=soup, position=position, twebview=twebview) if self.filter_label_element(term, container=soup, position=position, twebview=twebview) else []

                if self.base_container in container_selector:
                    container = self.containers_filter(containers)

                if self.webapp_shadowroot() and main_container == 'wa-tgrid':
                    wa_tgrid_label = None
                    while(time.time() < endtime and wa_tgrid_label is None):
                        for container in containers:
                            labels = self.driver.execute_script("return arguments[0].shadowRoot.querySelectorAll('label')", self.soup_to_selenium(container))
                            labels_not_none = list(filter(lambda x: x is not None, labels))
                            if len(labels_not_none) > 0:
                                labels_displayed = list(filter(lambda x: x.is_displayed(), labels_not_none))
                                wa_tgrid_label = list(filter(lambda x: term.lower() in x.text.lower(), labels_displayed))
                                if wa_tgrid_label:
                                    return wa_tgrid_label

                else:
                    container = next(iter(containers), None) if isinstance(containers, list) else container

            if container is None:
                raise Exception(f"Web Scrap couldn't find container - term: {term}")

            if (scrap_type == enum.ScrapType.TEXT):
                if label:
                    return self.find_label_element(term, container, input_field=input_field, direction=direction, position=position)
                elif not re.match(r"\w+(_)", term):
                    return self.filter_label_element(term, container, position=position, twebview=twebview) if self.filter_label_element(term, container, position=position, twebview=twebview) else []
                else:
                    return list(filter(lambda x: term.lower() in x.text.lower(), container.select("div > *")))
            elif (scrap_type == enum.ScrapType.CSS_SELECTOR):
                if self.webapp_shadowroot():
                    self.scroll_to_container(container, term)
                return list(filter(lambda x: self.element_is_displayed(x, twebview=twebview), container.select(term)))
            elif (scrap_type == enum.ScrapType.MIXED and optional_term is not None):
                if self.webapp_shadowroot() and not twebview:
                    return self.selenium_web_scrap(term, container, optional_term, second_term, match_case)
                else:
                    return list(filter(lambda x: term.lower() in x.text.lower(), container.select(optional_term)))
            elif (scrap_type == enum.ScrapType.SCRIPT):
                script_result = self.driver.execute_script(term)
                return script_result if isinstance(script_result, list) else []
            else:
                return []
        except AssertionError:
            raise
        except Exception as e:
            logger().exception(str(e))

    def scroll_to_container(self, container, term):
        """
        [Internal]

        Scrolls to the first element matching the CSS selector within the container.

        :param container: BeautifulSoup container element to search within.
        :type container: BeautifulSoup object
        :param term: CSS selector string used to find the target element.
        :type term: str
        """
        scroll_container = container.select(term)

        if scroll_container:
            if isinstance(scroll_container, list):
                self.scroll_to_element(self.soup_to_selenium(container.select(term)[0]))
            else:
                self.scroll_to_element(self.soup_to_selenium(container.select(term)))

    def selenium_web_scrap(self, term, container, optional_term, second_term=None, match_case=False):
        """
        [Internal]
        Return selenium web element
        """
        regx_sub = r"[\n?\s?]"
        elements = []
        element = []
        try:
            if second_term:
                labels_list = list(map(
                    lambda x: self.driver.execute_script(
                        f"return arguments[0].shadowRoot.querySelectorAll('label, span, wa-dialog-header, wa-tree-node, {second_term}')",
                        self.soup_to_selenium(x)),
                    container.select(optional_term)))

                if len(list(filter(lambda x: x is not None and x, labels_list))) == 0:
                    labels_list = list(map(
                        lambda x: self.driver.execute_script(
                            f"return arguments[0].querySelectorAll('label, span, wa-dialog-header, {second_term}')",
                            self.soup_to_selenium(x)),
                        container.select(optional_term)))
            else:
                labels_list = list(map(
                    lambda x: self.driver.execute_script(
                        f"return arguments[0].shadowRoot.querySelectorAll('label, span, wa-dialog-header, wa-tree-node')",
                        self.soup_to_selenium(x)),
                    container.select(optional_term)))

            if len(labels_list) == 0:
                labels_list = [self.driver.execute_script(
                    f"return arguments[0].shadowRoot.querySelectorAll('label, span, wa-dialog-header, wa-tree-node')",
                    self.soup_to_selenium(container))]

            for labels in labels_list:
                labels_not_none = list(filter(lambda x: x is not None and x, labels))
                if len(labels_not_none) > 0:
                    labels_displayed = list(filter(lambda x: x.is_displayed(), labels_not_none))
                    if '.dict-tfolder' in optional_term:
                        if container.select('.dict-tfolder') and self.search_navigation_bar(container.select('.dict-tfolder')):
                            labels_displayed = labels_not_none
                    if labels_displayed:
                        element = list(filter(lambda x: term.lower() in x.text.lower().replace('\n', ''), labels_displayed))

                        if (len(element) > 1) or match_case and element:
                            element = next(iter(list(filter(lambda x: term.lower().strip() == x.text.lower().replace('\n', ''), element))),None)
                        else:
                            element = next(iter(element), None)
                        if not element and match_case == False:
                            element = next(iter(list(filter(lambda x: term.lower() in x.get_attribute('textContent').lower().replace('\n', '').replace('\t', ''), labels_displayed))),
                                       None)
                        if not element and len(labels_not_none) >= 1 and match_case == False:
                            element = list(filter(lambda x: re.sub(regx_sub,'', term).lower() in re.sub(regx_sub,'', x.text).lower(), labels_displayed))
                        if element:
                            elements.append(element)
            if elements:
                return elements

            if not element:
                header = self.execute_js_selector('wa-dialog-header', self.soup_to_selenium(container))
                if header:
                    if match_case:
                        element = next(iter(list(filter(
                            lambda x: term.lower() == x.get_attribute('textContent').lower().replace('\n', '').replace(
                                '\t', ''), header))), None)
                    else:
                        element = next(iter(list(filter(lambda x: term.lower() in x.get_attribute('textContent').lower().replace('\n', '').replace('\t',''), header))), None)
                    if element:
                        return [element]

                multi_get = []
                multi_get = container.select('wa-multi-get')
                if not multi_get:
                    multi_get = self.execute_js_selector('wa-multi-get', self.soup_to_selenium(container)) or []
                else:
                    multi_get = list(map(lambda x: self.soup_to_selenium(x), multi_get))

                if multi_get:
                    if match_case:
                        element = next(iter(list(filter(
                            lambda x: x and hasattr(x, 'get_attribute') and term.lower().replace('\n', '').replace('\t','').replace('\r','').replace(' ','') == (x.get_attribute('contexttext') or '').lower().replace('\n', '').replace('\t','').replace('\r','').replace(' ',''), 
                            multi_get))), None)
                    else:
                        element = next(iter(list(filter(lambda x: x and hasattr(x, 'get_attribute') and term.lower().replace('\n', '').replace('\t','').replace('\r','').replace(' ','') in (x.get_attribute('contexttext') or '').lower().replace('\n', '').replace('\t','').replace('\r','').replace(' ',''), multi_get))), None)
                    if element:
                        return [element]
        except:
            return None


    def search_navigation_bar(self, container):
        """
        [Internal]
        Searches for navigation buttons into bs4 object.

        :return: selenium object or None
        :rtype: navigation selenium object

        Usage:
        >>> # Calling the method:
        >>> self.search_navigation_bar(container)
        """
        if container and isinstance(container, list):
            container = next(iter(container), None)
            container = self.soup_to_selenium(container)
        if container:
            tab_bar = self.driver.execute_script(f"return arguments[0].shadowRoot.querySelector('wa-tab-bar').shadowRoot.querySelector('.navigation')", container)
        return tab_bar


    def search_for_errors(self, check_help=True):
        """
        [Internal]
        Searches for errors and alerts in the screen.
        Usage:
        >>> # Calling the method:
        >>> self.search_for_errors()
        """
        endtime = time.time() + self.config.time_out
        soup = None
        top_layer = None

        while(time.time() < endtime and not soup):
            soup = self.get_current_DOM()

        try:
            if not soup:
                self.log_error("Search for erros couldn't find DOM")
            message = ""
            if self.webapp_shadowroot():
                selector = "wa-dialog"
            else:
                selector = ".tmodaldialog, .ui-dialog"
            tmodal_list = list(filter(lambda x: self.element_is_displayed(x), soup.select(selector)))
            top_layer = next(iter(self.zindex_sort(tmodal_list, True)), None)

        except AttributeError as e:
            self.log_error(f"Search for erros couldn't find DOM\n Exception: {str(e)}")

        if not top_layer:
            return None

        if self.webapp_shadowroot():
            icon_alert = next(iter(top_layer.select("wa-image[src*='fwskin_info_ico.png']")), None)
        else:
            icon_alert = next(iter(top_layer.select("img[src*='fwskin_info_ico.png']")), None)

        if self.webapp_shadowroot():
            icon_error_log = next(iter(top_layer.select("wa-image[src*='openclosing.png']")), None)
        else:
            icon_error_log = next(iter(top_layer.select("img[src*='openclosing.png']")), None)

        if (not icon_alert or not check_help) and not icon_error_log:
            return None

        if icon_alert:
            if self.webapp_shadowroot():
                label = reduce(lambda x,y: f"{x} {y}", map(lambda x: x.get('caption').strip(), top_layer.select(".dict-tsay")))
            else:
                label = reduce(lambda x,y: f"{x} {y}", map(lambda x: x.text.strip(), top_layer.select(".tsay label")))
            if self.language.messages.error_msg_required in label:
                message = self.language.messages.error_msg_required
            elif "help:" in label.lower() and self.language.problem in label:
                message = label
            else:
                return None

        elif icon_error_log:
            if self.webapp_shadowroot():
                label = reduce(lambda x,y: f"{x} {y}", map(lambda x: x.get('caption').strip(), top_layer.select(".dict-tbutton")))
                textarea = next(iter(top_layer.select(".dict-tmultiget")), None)
                textarea_value = textarea.get('contexttext')
            else:
                label = reduce(lambda x,y: f"{x} {y}", map(lambda x: x.text.strip(), top_layer.select(".tsay label")))
                textarea = next(iter(top_layer.select("textarea")), None)
                textarea_value = self.driver.execute_script(f"return arguments[0].value", self.driver.find_element(By.XPATH, xpath_soup(textarea)))

            error_paragraphs = re.split(r'\n\s*\n', textarea_value.strip())
            error_message = f"Error Log: {error_paragraphs[0]} - {error_paragraphs[1]}" if len(error_paragraphs) > 2 else label
            message = error_message.replace("\n", " ")

            if self.webapp_shadowroot():
                button = next(iter(filter(lambda x: self.language.details.lower() in x.get('caption').lower().replace('<u>', '').replace('</u>',''),top_layer.select("wa-button"))), None)
                self.driver.execute_script(f"return arguments[0].click()", self.soup_to_selenium(button))
            else:
                button = next(iter(filter(lambda x: self.language.details.lower() in x.text.lower(),top_layer.select("button"))), None)
                self.click(self.driver.find_element(By.XPATH, xpath_soup(button)))
            time.sleep(1)
        self.restart_counter += 1
        self.log_error(message)

    def create_message(self, args, message_type=enum.MessageType.CORRECT):
        """
        [Internal]

        Returns default messages used all throughout the class based on input parameters.

        Each message type has a different number of placeholders to be passed as a list through args parameter:

        Correct Message = *"{} Value of field {} is correct!"* - **2 placeholders**

        Incorrect Message = *"{} Value expected for field \"{}\" ({}) is not equal to what was found ({})."* - **3 placeholders**

        Disabled Message = *"{} Field \"{}\" is disabled."* - **2 placeholders**

        AssertError Message = *"Failed: Value expected for field {}: \"{}\" is different from what was found \"{}\"."* - **2 placeholders**

        :param args: A list of strings to be replaced in each message.
        :type args: List of str
        :param message_type: Enum of which message type should be created. - **Default:** enum.MessageType.Correct
        :type message_type: enum.MessageType

        Usage:

        >>> # Calling the method:
        >>> message = self.create_message([txtaux, field, user_value, captured_value], enum.MessageType.INCORRECT)
        """
        correctMessage = "{} Value of field {} is correct!"
        incorrectMessage = "{} Value expected for field \"{}\" ({}) is not equal to what was found ({})."
        disabledMessage = "{} Field \"{}\" is disabled."
        assertErrorMessage = "Failed: Value expected for field {}: \"{}\" is different from what was found \"{}\"."

        entrypoint_function = self.utils.get_main_entrypoint_from_stack()
        entrypoint = f" [{entrypoint_function}]" if entrypoint_function and entrypoint_function != "function_name" else ""

        if message_type == enum.MessageType.INCORRECT:
            return entrypoint + incorrectMessage.format(args[0], args[1], args[2], args[3])
        elif message_type == enum.MessageType.DISABLED:
            return entrypoint + disabledMessage.format(args[0], args[1])
        elif message_type == enum.MessageType.ASSERTERROR:
            return entrypoint + assertErrorMessage.format(args[0], args[1], args[2])
        else:
            return entrypoint + correctMessage.format(args[0], args[1])

    def element_exists(self, term, scrap_type=enum.ScrapType.TEXT, position=0, optional_term="", main_container="", check_error=True, twebview=False, second_term=None):
        """
        [Internal]

        Returns a boolean if element exists on the screen.

        :param term: The first term to use on a search of element
        :type term: str
        :param scrap_type: Type of element search. - **Default:** enum.ScrapType.TEXT
        :type scrap_type: enum.ScrapType
        :param position: Position which element is located. - **Default:** 0
        :type position: int
        :param optional_term: Second term to use on a search of element. Used in MIXED search. - **Default:** "" (empty string)
        :type optional_term: str

        :return: True if element is present. False if element is not present.
        :rtype: bool

        Usage:

        >>> element_is_present = element_exists(term=".ui-dialog", scrap_type=enum.ScrapType.CSS_SELECTOR)
        >>> element_is_present = element_exists(term=".tmodaldialog.twidget", scrap_type=enum.ScrapType.CSS_SELECTOR, position=initial_layer+1)
        >>> element_is_present = element_exists(term=text, scrap_type=enum.ScrapType.MIXED, optional_term=".tsay")
        """

        if not main_container:
            main_container = ".tmodaldialog,.ui-dialog, wa-text-input, wa-dialog, body"

        element_list = []
        containers = None
        self.twebview_context = twebview

        self.base_container = "wa-dialog" if self.webapp_shadowroot() else ".tmodaldialog"

        if scrap_type == enum.ScrapType.SCRIPT:
            return bool(self.driver.execute_script(term))
        elif (scrap_type != enum.ScrapType.MIXED and not (scrap_type == enum.ScrapType.TEXT and not re.match(r"\w+(_)", term))):
            selector = term
            if scrap_type == enum.ScrapType.CSS_SELECTOR:
                by = By.CSS_SELECTOR
            elif scrap_type == enum.ScrapType.XPATH:
                by = By.XPATH
            elif scrap_type == enum.ScrapType.TEXT:
                by = By.CSS_SELECTOR
                selector = f"[name*='{term}']"

            if scrap_type != enum.ScrapType.XPATH:
                soup = self.get_current_DOM(twebview=twebview)

                if not soup:
                    return False

                if check_error:
                    self.search_for_errors()

                container_selector = self.base_container
                if (main_container is not None):
                    container_selector = main_container

                try:
                    containers_soup = list(filter(lambda x: self.element_is_displayed(x), soup.select(container_selector)))                    

                    if not containers_soup:
                        return False

                    containers = self.zindex_sort(containers_soup, reverse=True)

                except Exception as e:
                    logger().exception(f"Warning element_exists containers exception:\n {str(e)}")
                    pass

                if self.base_container in container_selector:
                    container = self.containers_filter(containers)

                container = next(iter(containers), None) if isinstance(containers, list) else containers

                if not container:
                    return False

                try:
                    container_element = self.driver.find_element(By.XPATH, xpath_soup(container))
                except:
                    return False
            else:
                container_element = self.driver
            try:
                if twebview:
                    self.switch_to_iframe()
                    element_list = list(filter(lambda x: x.is_displayed(), self.driver.find_elements(By.CSS_SELECTOR, selector)))
                else:
                    element_list = list(filter(lambda x: x.is_displayed(), container_element.find_elements(by, selector)))
                    if not element_list:
                        self.driver.execute_script("return arguments[0].scrollIntoView(true);", self.soup_to_selenium(container))
                        element_list = list(filter(lambda x: x.is_displayed(), container_element.find_elements(by, selector)))
            except:
                pass
        else:
            if scrap_type == enum.ScrapType.MIXED:
                selector = optional_term
            else:
                selector = "div"

        if not element_list:
            element_list = self.web_scrap(term=term, scrap_type=scrap_type, optional_term=optional_term, main_container=main_container, check_error=check_error, second_term=second_term, twebview=twebview)
            if not element_list and f"wa-dialog[title*={self.language.warning}]" in term:
                return container_element.get_attribute('title') == self.language.warning
            if not element_list:
                return None

        if position == 0:
            return len(element_list) > 0
        else:
            return len(element_list) >= position

    def SetLateralMenu(self, menu_itens, save_input=True, click_menu_functional=False):
        """
        Navigates through the lateral menu using provided menu path.
        e.g. "MenuItem1 > MenuItem2 > MenuItem3"

        :param menu_itens: String with the path to the menu.
        :type menu_itens: str
        :param save_input: Boolean if all input info should be saved for later usage. Leave this flag 'True' if you are not sure. **Default:** True
        :type save_input: bool

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetLateralMenu("Updates > Registers > Products > Groups")
        """

        submenu = ""
        wait_screen = True if menu_itens != self.language.menu_about else False
        used_ids = []

        if self.config.log_info_config:
            self.set_log_info_config()

        if self.config.new_log:
            if not self.check_release_newlog() and wait_screen:
                self.log_error_newlog()

        if save_input:
            self.config.routine_type = 'SetLateralMenu'
            self.config.routine = menu_itens

        if self.webapp_shadowroot():
            menu_term = ".dict-tmenu"
            menu_itens_term = ".dict-tmenuitem"
            term = f"[caption^='{self.language.news}']"
            optional_term_news = ""
            scrap_type = enum.ScrapType.CSS_SELECTOR
        else:
            menu_term = ".tmenu"
            menu_itens_term = ".tmenuitem"
            term = self.language.news
            optional_term_news = ".tmodaldialog > .tpanel > .tsay"
            scrap_type = enum.ScrapType.MIXED

        logger().info(f"Navigating lateral menu: {menu_itens}")

        endtime = time.time() + self.config.time_out
        menu_itens = list(map(str.strip, menu_itens.split(">")))

        self.escape_to_main_menu()

        # Se o restart() já navegou o menu lateral via emit, pula o restante.
        # Flag fica em self.config (singleton compartilhado), pois pode ter sido setada pelo PouiInternal.
        if getattr(self.config, '_lateral_menu_set_by_restart', False):
            self.config._lateral_menu_set_by_restart = False
            logger().debug(f"Lateral menu '{menu_itens}' already set by restart, skipping.")
            return

        self.wait_element(term=menu_term, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")

        soup = self.get_current_DOM()

        menu_xpath = soup.select(menu_term)
        menu = menu_xpath[0]
        child = menu
        count = 0
        last_index = len(menu_itens) - 1

        try:
            for index, menuitem in enumerate(menu_itens):
                logger().info(f'Menu item: "{menuitem}"')
                self.wait_blocker()
                self.wait_until_to(expected_condition="element_to_be_clickable", element=menu_term,
                                   locator=By.CSS_SELECTOR)
                self.wait_until_to(expected_condition="presence_of_all_elements_located",
                                   element=f'{menu_term} {menu_itens_term}', locator=By.CSS_SELECTOR)
                menu_item_presence = self.wait_element_timeout(term=menuitem, scrap_type=enum.ScrapType.MIXED,
                                                               timeout=self.config.time_out,
                                                               optional_term=menu_itens_term,
                                                               main_container="body, wa-dialog")

                if not menu_item_presence and submenu:
                    submenu().click()

                subMenuElements = self.get_current_DOM().select(menu_itens_term)


                while not subMenuElements or len(subMenuElements) < self.children_element_count(f"#{child.attrs['id']}",
                                                                                                menu_itens_term):
                    menu = self.get_current_DOM().select(f"#{child.attrs['id']}")[0]
                    subMenuElements = menu.select(menu_itens_term)
                    if time.time() > endtime and (
                            not subMenuElements or len(subMenuElements) < self.children_element_count(menu_term,
                                                                                                      menu_itens_term)):
                        self.restart_counter += 1
                        self.log_error(f"Couldn't find lateral menu")

                regex = r"(<[^>]*>)?"
                if self.webapp_shadowroot():
                    child = list(filter(
                        lambda x: hasattr(x, 'caption') and re.sub(regex, '', x['caption'].lower().strip()).startswith(
                            menuitem.lower().strip()), subMenuElements))
                else:
                    child = list(filter(lambda x: x.text.startswith(menuitem), subMenuElements))

                child = list(filter(lambda x: x.attrs['id'] not in used_ids, child))

                child = next(iter(child), None)

                if hasattr(child, 'attrs'):
                    used_ids.append(child.attrs['id'])

                self.scroll_to_element(self.soup_to_selenium(child))

                if not child or not self.element_is_displayed(child):
                    self.restart_counter += 1
                    self.log_error(f"Couldn't find menu item: {menuitem}")

                try:
                    self.wait.until(EC.element_to_be_clickable((By.XPATH, xpath_soup(child))))
                    submenu = lambda: self.driver.find_element(By.XPATH, xpath_soup(child))
                except:
                    logger().info(f'not child xpath')
                    self.wait.until(EC.element_to_be_clickable((By.ID, child['id'])))
                    submenu = lambda: self.driver.find_element(By.ID, child['id'])

                if subMenuElements and submenu():
                    self.expanded_menu(child)
                    self.scroll_to_element(submenu())
                    self.wait_until_to(expected_condition="element_to_be_clickable", element=child, locator=By.XPATH)
                    self.wait_blocker()
                    expanded = lambda: 'expanded' in submenu().get_attribute('class')
                    item_exist = lambda: self.element_exists(term=menuitem, scrap_type=enum.ScrapType.MIXED,
                                                             optional_term=menu_itens_term,
                                                             main_container="body, wa-dialog") and self.check_tmenu_screen()
                    tmodal = lambda: self.get_current_DOM().select('.tmodaldialog')

                    endtime = time.time() + self.config.time_out

                    clicked_menu = False

                    while time.time() < endtime and not clicked_menu and (
                        (index != last_index and not expanded()) or 
                        (index == last_index and item_exist() and not tmodal())
                    ):
                        if click_menu_functional:
                            clicked_menu = True
                        ActionChains(self.driver).move_to_element(submenu()).click().perform()
                        time.sleep(2)

                    if count < len(menu_itens) - 1:
                        if not self.webapp_shadowroot():
                            self.wait_element(term=menu_itens[count], scrap_type=enum.ScrapType.MIXED,
                                              optional_term=menu_itens_term, main_container="body")
                            menu = self.get_current_DOM().select(f"#{child.attrs['id']}")[0]
                else:
                    self.restart_counter += 1
                    self.log_error(f"Error - Menu Item does not exist: {menuitem}")
                count += 1

            used_ids = []
            if not self.webapp_shadowroot():
                if not re.search(r"\([0-9]\)$", child.text):
                    self.slm_click_last_item(f"#{child.attrs['id']} > label")

                start_time = time.time()
                child_is_displayed = True

                child_attrs = f"#{child.attrs['id']} > label"

                child_object = next(iter(
                    self.web_scrap(term=child_attrs, scrap_type=enum.ScrapType.CSS_SELECTOR,
                                   main_container="body")), None)

                counter_child = 1
                if menuitem != self.language.menu_about.split('>')[1].strip():
                    while (time.time() < endtime) and (child_is_displayed and counter_child <= 3):
                        time.sleep(1)

                        try:
                            if child_object:
                                child_element = lambda: self.soup_to_selenium(child_object)

                                if hasattr(child_element(), 'is_displayed'):
                                    child_is_displayed = child_element().is_displayed()

                                    elapsed_time = time.time() - start_time
                                    self.wait_blocker()
                                    time.sleep(1)

                                    if elapsed_time >= 20 and not click_menu_functional:
                                        start_time = time.time()
                                        logger().info(f'Trying an additional click in last menu item: "{menuitem}"')
                                        if not re.search(r"\([0-9]\)$", child.text):
                                            self.slm_click_last_item(f"#{child.attrs['id']} > label")
                            else:
                                counter_child += 1
                        except:
                            counter_child += 1

            if wait_screen and self.config.initial_program.lower() == 'sigaadv':
                self.close_warning_screen_after_routine()
                self.close_coin_screen_after_routine()
                self.close_news_screen_after_routine()

            self.wait_blocker()
            if self.element_exists(term=term, scrap_type=scrap_type,
                                   main_container="body", optional_term=optional_term_news):
                self.close_news_screen()

        except AssertionError as error:
            raise error
        except Exception as error:
            logger().exception(str(error))
            self.restart_counter += 1

    def expanded_menu(self, element):
        """
        [Internal]

        Collapses an expanded menu item by clicking its label until it is no longer expanded.

        :param element: BeautifulSoup element representing the menu item to collapse.
        :type element: BeautifulSoup object
        """
        if self.webapp_shadowroot():
            tmenu_term = '.dict-tmenu'
        else:
            tmenu_term = '.tmenu'

        expanded = lambda: True if "expanded" in self.get_current_DOM().select(f"#{element.attrs['id']}")[0].attrs['class'] else False

        endtime = time.time() + self.config.time_out
        while time.time() < endtime and expanded():
            self.wait_blocker()
            self.wait_element(term=tmenu_term, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")
            if self.webapp_shadowroot():
                span = self.find_child_element('span', element)
                parent_menu = next(iter(span), None)
            else:
                label_expanded = next(iter(element.select('label')), None)
                parent_menu = self.driver.find_element(By.XPATH, xpath_soup(label_expanded))
            self.scroll_to_element(parent_menu)
            self.wait_blocker()
            ActionChains(self.driver).move_to_element(parent_menu).click().perform()
            self.wait_element(term=tmenu_term, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")


    def tmenuitem_element(self, menu):
        """
        [Internal]

        Returns the visible menu items within the given menu element.

        :param menu: BeautifulSoup object representing the menu container.
        :type menu: BeautifulSoup object
        """
        subMenuElements = menu.select(".tmenuitem")
        subMenuElements = list(filter(lambda x: self.element_is_displayed(x), subMenuElements))


    def children_element_count(self, element_selector, children_selector):
        """
        [Internal]

        Returns the count of elements of a certain CSS Selector that exists within a certain element located also via CSS Selector.

        :param element_selector: The selector to find the first element.
        :type element_selector: str
        :param children_selector: The selector to find the children elements inside of the first element.
        :type children_selector: str

        :return: The count of elements matching the children_selector inside of element_selector.
        :rtype: int

        Usage:

        >>> # Calling the method:
        >>> self.children_element_count(".tmenu", ".tmenuitem")
        """
        script = f"return document.querySelector('{element_selector}').querySelectorAll('{children_selector}').length;"
        return int(self.driver.execute_script(script))


    def slm_click_last_item(self, sub_menu_child_label):
        """
        [Internal]

        SetLateralMenu, this method retry click in the last sub item
        """
        try:
            child_label = next(iter(self.web_scrap(term=sub_menu_child_label,
                scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")), None)
            child_label_s = self.soup_to_selenium(child_label)
            child_label_s.click()
        except Exception as e:
            if self.config.smart_test or self.config.debug_log:
                logger().warning(f"Warning SetLateralMenu click last item method exception: {str(e)} ")


    def get_shadowroot_button(self, button, term_button, position, check_error=True):
        """
        [Internal]

        Captures the button element inside a shadowroot container.

        :param button: Button caption to be located.
        :type button: str
        :param term_button: CSS selector used to locate the button candidates.
        :type term_button: str
        :param position: Index of the button among the filtered candidates.
        :type position: int
        :param check_error: Whether errors should be checked while waiting. - **Default:** True
        :type check_error: bool

        :return: The located button element (Tag or Selenium element) or None if not found.

        Usage:

        >>> next_button = self.get_shadowroot_button(button, term_button, position, check_error)
        """
        regex = r"(<[^>]*>)?"
        next_button = None
        filtered_buttons = []

        self.wait_element_timeout(term=button, scrap_type=enum.ScrapType.MIXED, optional_term=term_button, timeout=10, step=0.1, check_error=check_error)
        self.containers_selectors["GetCurrentContainer"] = "wa-dialog, wa-message-box,.tmodaldialog, body"
        container = self.get_current_container()
        logger().debug(
            f"  [DEBUG] get_shadowroot_button container: tag={container.name if container else None} "
            f"id={container.attrs.get('id') if container else None}"
        )
        button_candidates = container.select(term_button)

        if button_candidates:
            filtered_buttons = list(filter(lambda x: hasattr(x, 'caption') and button.lower() in re.sub(regex, '', x['caption'].lower()) and self.element_is_displayed(x), button_candidates))

            # Prefers buttons whose caption is equal to the requested one (e.g. "Liquidar" instead of "Reliquidar").
            # Falls back to the "contains" result when there are not enough exact matches for the position.
            exact_match = list(filter(lambda x: re.sub(regex, '', x['caption']).strip().lower() == button.strip().lower(), filtered_buttons))
            if len(exact_match) > position:
                filtered_buttons = exact_match
                logger().debug(f"'{button}': exact match")
            elif filtered_buttons:
                logger().debug(f"'{button}': partial match")

            if not filtered_buttons:
                filtered_buttons = self.return_soup_by_selenium(elements=button_candidates, term=button, selectors='label, span')
        else:
            footer = self.execute_js_selector('footer', self.soup_to_selenium(container), get_all=False)
            if footer:
                footer_buttons = self.execute_js_selector("wa-button", footer)
                if not footer_buttons:
                    footer_buttons = footer.find_elements(By.CSS_SELECTOR, "wa-button")
                if footer_buttons:
                    filtered_buttons = list(filter(lambda x: x.text.strip().replace('\n', '') == button.strip().replace(' \n ', ''), footer_buttons))

        # Fallback: botao em foco entre os candidatos
        if not (filtered_buttons and len(filtered_buttons) - 1 >= position):
            focus_buttons = list(filter(lambda x: (hasattr(x, 'caption') and button.lower() in re.sub(regex, '', x['caption'].lower())) and 'focus' in x.get('class'), button_candidates))

            # Same preference for the exact caption among the focused buttons.
            exact_match = list(filter(lambda x: re.sub(regex, '', x['caption']).strip().lower() == button.strip().lower(), focus_buttons))
            if len(exact_match) > position:
                focus_buttons = exact_match
                logger().debug(f"'{button}': exact match (focus)")
            elif focus_buttons:
                logger().debug(f"'{button}': partial match (focus)")

            if focus_buttons:
                filtered_buttons = focus_buttons

        # Fallback: busca ampla via web_scrap
        if not filtered_buttons:
            filtered_buttons = self.web_scrap(term=button, scrap_type=enum.ScrapType.MIXED, optional_term="wa-button", main_container=self.containers_selectors["SetButton"], check_error=check_error)

        if filtered_buttons and len(filtered_buttons) - 1 >= position:
            parents_actives = list(filter(lambda x: self.filter_active_tabs(x), filtered_buttons))
            if parents_actives:
                filtered_buttons = parents_actives
            next_button = filtered_buttons[position]

        return next_button

    def SetButton(self, button, sub_item="", position=1, check_error=True):
        """
        Method that clicks on a button on the screen.

        :param button: Button to be clicked.
        :type button: str
        :param sub_item: Sub item to be clicked inside the first button. - **Default:** "" (empty string)
        :type sub_item: str
        :param position: Position which element is located. - **Default:** 1
        :type position: int

        > ️ **Warning:**
        > SetButton now applies an internal click verification with automatic retry
        > (up to 3 attempts with progressive strategies) when no click effect is detected.
        > This behavior is internal and does not change the method signature.
        >
        > If there are a sequence of similar buttons. Example:
        `self.oHelper.SetButton("Salvar")`
        `self.oHelper.SetButton("Salvar")`
        We recomend insert some wait of elements method between them, like WaitShow, WaitHide... etc.
        This way you ensure the correct element be selected in correct screen.

        Usage:

        >>> # Calling the method to click on a regular button:
        >>> oHelper.SetButton("Add")
        >>> #-------------------------------------------------
        >>> # Calling the method to click on a sub item inside a button.
        >>> oHelper.SetButton("Other Actions", "Process")
        >>> #-------------------------------------------------
        >>> # Calling the method to click on a sub item inside a button, this form is an alternative.
        >>> oHelper.SetButton("Other Actions", "Process, Process_02, Process_03")
        """
        logger().info(f"Clicking on {button}")

        # Only the first SetButton usage in the session ignores the
        # element_is_on_top filter. Subsequent calls keep the normal behavior.
        first_setbutton_use = not getattr(self, "_setbutton_used", False)
        self._setbutton_used = True

        self.wait_blocker()
        self.get_current_container_with_id(timeout=10)

        if self.webapp_shadowroot():
            term_button="wa-button"
        else:
            term_button="button, .thbutton"

        id_container = None
        container = self.get_current_container()
        if container  and 'id' in container.attrs:
            id_container = container.attrs['id']

        try:
            restore_zoom = False
            restore_zoom_recaptured = False
            soup_element  = ""
            id_parent_element = None
            if (button.lower().strip() == "x"):
                self.set_button_x(position, check_error)
                return
            elif (button.strip() == "?"):
                self.set_button_character(term=button, position=position, check_error=check_error)
                return
            else:
                self.wait_element_timeout(term=button, scrap_type=enum.ScrapType.MIXED, optional_term=term_button, timeout=10, step=0.1, check_error=check_error)
                position -= 1

            layers = 0
            if button in [self.language.confirm, self.language.save]:
                layers = len(self.driver.find_elements(By.CSS_SELECTOR, ".tmodaldialog"))

            success = False
            endtime = time.time() + self.config.time_out
            starttime = time.time()

            if self.config.smart_test or self.config.debug_log:
                logger().debug(f"***System Info*** Before Clicking on button:{button}")
                system_info()

            next_button = None
            # Fallback para o caso do botão estar visível (element_is_displayed) porém
            # nunca no topo (element_is_on_top). Enquanto houver tempo o laço ignora esse
            # candidato, mas se o timeout for atingido ele é aproveitado fora do laço.
            displayed_only_element = None
            displayed_only_id_parent = None
            displayed_only_restore_zoom = False
            while(time.time() < endtime and not soup_element):
                # Throughout the whole timeout, also require the element to be the topmost one
                # at its center point (not intercepted by an overlay). The separate on_top
                # filter is now enforced for the entire time_out instead of only the first half.
                # The very first SetButton usage always skips this on_top check.
                enforce_on_top = (not first_setbutton_use) and (time.time() < endtime)
                if self.webapp_shadowroot():
                    next_button = self.get_shadowroot_button(button, term_button, position, check_error)

                    if next_button:
                        id_parent_element = next_button['id'] if hasattr(next_button, 'id') and type(next_button) == Tag else None
                        candidate_element = self.soup_to_selenium(next_button) if type(next_button) == Tag else next_button
                        self.scroll_to_element(candidate_element)

                        # Só aceita de imediato quando o botão está visível E no topo.
                        # Quando está visível mas não no topo, guarda como fallback e mantém
                        # o laço rodando (soup_element continua vazio) até o timeout.
                        if candidate_element and self.element_is_displayed(candidate_element):
                            if not enforce_on_top or self.element_is_on_top(candidate_element):
                                soup_element = candidate_element
                            else:
                                displayed_only_element = candidate_element
                                displayed_only_id_parent = id_parent_element
                                displayed_only_restore_zoom = restore_zoom
                        else:
                            # Não está visível: aplica zoom out para tentar trazê-lo à tela e reavalia.
                            bodySoup = self.get_current_DOM().select('body')
                            self.driver.execute_script("arguments[0].style.cssText+='transform: scale(0.8)';", self.soup_to_selenium(bodySoup[0]))
                            restore_zoom = True
                            if candidate_element and self.element_is_displayed(candidate_element):
                                if not enforce_on_top or self.element_is_on_top(candidate_element):
                                    soup_element = candidate_element
                                else:
                                    displayed_only_element = candidate_element
                                    displayed_only_id_parent = id_parent_element
                                    displayed_only_restore_zoom = restore_zoom

                else:
                    soup_objects = self.web_scrap(term=button, scrap_type=enum.ScrapType.MIXED, optional_term="button, .thbutton", main_container = self.containers_selectors["SetButton"], check_error=check_error)

                    if isinstance(soup_objects, list):
                        soup_objects = list(filter(lambda x: self.element_is_displayed(x), soup_objects ))

                    if soup_objects and len(soup_objects) - 1 >= position:
                        self.wait_until_to( expected_condition = "element_to_be_clickable", element = soup_objects[position], locator = By.XPATH, timeout=True)
                        soup_element = lambda : self.soup_to_selenium(soup_objects[position])
                        parent_element = self.soup_to_selenium(soup_objects[0].parent)
                        id_parent_element = parent_element.get_attribute('id')

            # Verificação feita fora do laço para evitar falta de atribuição por timing errado:
            # se o timeout foi atingido sem um elemento visível E no topo, mas existe um
            # candidato apenas visível (reprovado somente no filtro element_is_on_top),
            # mantém esse candidato para permitir que o método prossiga.
            if not soup_element and displayed_only_element is not None:
                soup_element = displayed_only_element
                id_parent_element = displayed_only_id_parent
                if displayed_only_restore_zoom:
                    restore_zoom = True

            if self.config.smart_test:
                logger().debug(f"SetButton: search for button '{button}' finished. Elapsed time: {time.time() - starttime:.2f} seconds")

            if not soup_element:
                try:
                    logger().debug("Trying to find element without blocked-container filtering.")

                    self.filter_blocked_containers = False                    
                    next_button = self.get_shadowroot_button(button, term_button, position, check_error=False)
                    if next_button:
                        soup_element = self.soup_to_selenium(next_button) if type(next_button) == Tag else next_button
                        logger().debug("Element found without blocked-container filtering.")
                    
                    else:
                        logger().debug(f"Couldn't find button '{button}' even without blocked-container filtering.")
                
                except Exception as e:
                    logger().debug(f"Fallback search without blocked-container filtering failed: {e}")
                
                finally:
                    self.filter_blocked_containers = True

            if not soup_element:
                other_action = self.web_scrap(term=self.language.other_actions, scrap_type=enum.ScrapType.MIXED, optional_term=term_button, check_error=check_error)
                if (other_action is None or not hasattr(other_action, "name") and not hasattr(other_action, "parent")):
                    self.log_error(f"Couldn't find element: {button}")

                other_action_element = lambda : self.soup_to_selenium(next(iter(other_action)))

                self.scroll_to_element(other_action_element())
                self.click(other_action_element())

                success = self.click_sub_menu(button if button.lower() != self.language.other_actions.lower() else sub_item)
                if success:
                    return
                else:
                    self.log_error(f"Element {button} not found!")

            if soup_element:
                # Captura estado antes do clique para verificação posterior
                initial_container_id = None
                container_before_click = self.get_current_container()
                if container_before_click and 'id' in container_before_click.attrs:
                    initial_container_id = container_before_click.attrs['id']
                else:
                    self.get_current_container_without_filter()

                button_element_id = None
                button_element_id = soup_element.get_attribute('id') or 'unknow'
                current_clicked_element = soup_element() if callable(soup_element) else soup_element

                rows_box_state_before = []
                rows = []
                initial_dom_hash = hash(str(self.get_current_DOM()))
                button_text_before = soup_element.text.strip()
                skip_focus_retry = True
                container_texts_before = self.get_current_container_texts()
                df_before, grids_on_screen_before = self.grid_dataframe(grid_number=0, wait=False, check_error=False, current_container=True, throw_error=False)
                if grids_on_screen_before:
                    # get grid rows
                    rows = self.execute_js_selector('tr', self.soup_to_selenium(grids_on_screen_before))
                    if rows:
                        # get box state
                        rows_box_state_before = list(map(lambda x: self.get_row_divs_style(x), rows))

                initial_layers = self.check_layers(".tmodaldialog, wa-dialog, wa-message-box, .ui-dialog")
                popup_before = self.check_layers(".tmenupopupitem, wa-menu-popup")

                click_attempt = 0
                click_verified = False
                recaptured = False
                half_time = starttime + (self.config.time_out / 2)
                # 'endtime' is shared with the element search phase. If that search used up the
                # whole time_out, the click/verification loop below would never run and the
                # button would be found but never clicked. Grant a fresh time_out for the click
                # phase, recomputing 'half_time' since it was based on the original 'starttime'.
                if time.time() > endtime:
                    endtime = time.time() + self.config.time_out
                    half_time = time.time() + (self.config.time_out / 2)

                while not click_verified and ( time.time() < endtime):
                    # Recaptura única, no meio do time_out, quando o clique ainda não foi
                    # verificado — evita reutilizar um soup_element obsoleto capturado da
                    # tela anterior durante uma transição.
                    if not recaptured and time.time() >= half_time:
                        logger().debug(
                            f"  [RECAPTURE] Click on '{button}' not verified within first half of time_out; "
                            f"recapturing element (container may have changed after transition)"
                        )
                        new_element, new_restore_zoom = self.recapture_setbutton_element(button, term_button, position, check_error)
                        if new_element is not None:
                            soup_element = new_element
                            restore_zoom_recaptured = new_restore_zoom
                            try:
                                button_element_id = soup_element.get_attribute('id') or 'unknow'
                            except Exception:
                                button_element_id = 'unknow'
                            current_clicked_element = soup_element() if callable(soup_element) else soup_element
                            logger().debug(f"  [RECAPTURE] New element captured (id: {button_element_id})")
                        else:
                            logger().warning(f"  [RECAPTURE] Could not recapture '{button}'; keeping previously captured element")
                        recaptured = True

                        # Rebaseline do estado pré-clique após a transição, para que os
                        # checks de verificação existentes comparem contra o estado correto.
                        container_before_click = self.get_current_container()
                        if container_before_click and 'id' in container_before_click.attrs:
                            initial_container_id = container_before_click.attrs['id']
                        else:
                            self.get_current_container_without_filter()
                        initial_dom_hash = hash(str(self.get_current_DOM()))
                        skip_focus_retry = True
                        container_texts_before = self.get_current_container_texts()
                        df_before, grids_on_screen_before = self.grid_dataframe(grid_number=0, wait=False, check_error=False, current_container=True, throw_error=False)
                        rows = []
                        rows_box_state_before = []
                        if grids_on_screen_before:
                            rows = self.execute_js_selector('tr', self.soup_to_selenium(grids_on_screen_before))
                            if rows:
                                rows_box_state_before = list(map(lambda x: self.get_row_divs_style(x), rows))
                        initial_layers = self.check_layers(".tmodaldialog, wa-dialog, wa-message-box, .ui-dialog")
                        popup_before = self.check_layers(".tmenupopupitem, wa-menu-popup")

                    click_attempt += 1

                    logger().debug(
                        f"Click attempt {click_attempt} (recaptured={recaptured}) "
                        f"on '{button}' (id: {button_element_id} in container: {initial_container_id})"
                    )

                    logger().debug(f"  [DEBUG] Container Before Infos: tag={container_before_click.name if container_before_click else None}")
                    container_texts_before_str = " ".join(str(x) for x in container_texts_before if x is not None) if container_texts_before else ""
                    logger().debug(f"  [DEBUG] Container Before Text value={re.sub(r'[\n\t]', '', container_texts_before_str)[:10].strip()}")

                    self.scroll_to_element(soup_element)
                    self.set_element_focus(soup_element)

                    # Small delay to ensure stability (avoids clicking during transitions)
                    time.sleep(0.5)

                    # O send_action já cicla internamente entre JS, ActionChains e
                    # Selenium, então uma única chamada cobre as técnicas de clique.
                    # Limitamos o tempo para que o controle retorne a este laço e a
                    # verificação/recaptura possam atuar: antes da recaptura, até o
                    # half_time; depois, até o endtime restante (piso mínimo para
                    # permitir ao menos um ciclo completo de tipos de clique).
                    if not recaptured:
                        send_action_timeout = half_time - time.time()
                    else:
                        send_action_timeout = endtime - time.time()
                    if send_action_timeout < 10:
                        send_action_timeout = 10
                    self.send_action(action=self.click, element=lambda: soup_element, timeout=send_action_timeout)

                    if button.lower() == self.language.other_actions.lower():
                        popup_item = lambda: self.wait_element_timeout(term=".tmenupopupitem, wa-menu-popup", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body", check_error=False)
                        while time.time() < endtime and not popup_item():
                            self.click(soup_element)

                    if restore_zoom or restore_zoom_recaptured:
                        bodySoup = self.get_current_DOM().select('body')
                        self.driver.execute_script("arguments[0].style.cssText+='transform: scale(1)';", self.soup_to_selenium(bodySoup[0]))
                        soup_element = soup_element if self.element_is_displayed(soup_element) else None

                    # Verification: waits up to 3s to detect click effect
                    verification_timeout = time.time() + 3
                    while time.time() < verification_timeout and not click_verified:
                        time.sleep(0.5)
                        try:
                            # Check 1: Did the container change?
                            current_container = self.get_current_container()
                            logger().debug(f"  [DEBUG] Current Container Infos: tag={current_container.name if current_container else None} / id={current_container.attrs.get('id') if current_container else None} ")
                            if current_container and 'id' in current_container.attrs:
                                current_container_id = current_container.attrs['id']
                                if initial_container_id and initial_container_id != current_container_id:
                                    click_verified = True
                                    logger().debug("  [OK] Click verified: container changed")
                                    break
                            else:
                                self.get_current_container_without_filter()

                            # Check 2: Did the container texts changed?
                            current_container_texts = self.get_current_container_texts()
                            current_container_texts_str = " ".join(str(x) for x in current_container_texts if x is not None) if current_container_texts else ""
                            logger().debug(f"  [DEBUG] Current Container Text value={re.sub(r'[\n\t]', '', current_container_texts_str)[:10]}")
                            if container_texts_before != current_container_texts:
                                click_verified = True
                                logger().debug("  [OK] Click verified: container text changed")
                                break

                            # Check exceptions
                            button_exception = button.strip().lower() == self.language.copy.lower()
                            if button_exception:
                                click_verified = True
                                logger().debug("  [OK] Click verified: exceptions")
                                break

                            # Check 3: Did the grids changed?
                            df_after, grids_on_screen_after = self.grid_dataframe(grid_number=0, wait=False, check_error=False, 
                                                                                  current_container=True, throw_error=False)
                            if grids_on_screen_before or grids_on_screen_after:
                                grid_structure_changed = str(grids_on_screen_before) != str(grids_on_screen_after)
                                df_content_changed = not df_before.equals(df_after)
                                rows_box_state_after = list(map(lambda x: self.get_row_divs_style(x), rows))
                                rows_state_changed = rows_box_state_after != rows_box_state_before
                                if grid_structure_changed or df_content_changed or rows_state_changed:
                                    click_verified = True
                                    logger().debug("  [OK] Click verified: Grids changed")
                                    break

                            # Check 4: Did a new modal/dialog appear?
                            current_layers = self.check_layers(".tmodaldialog, wa-dialog, wa-message-box, .ui-dialog")
                            if current_layers != initial_layers:
                                click_verified = True
                                logger().debug(f"  [OK] Click verified: new modal/dialog appeared (layers changed from {initial_layers} to {current_layers})")
                                break

                            if click_verified:
                                break

                            # Check 5: Did a new popup appear?
                            popup_after = self.check_layers(".tmenupopupitem, wa-menu-popup")
                            if popup_before != popup_after:
                                click_verified = True
                                logger().debug(f"  [OK] Click verified: popup appeared (popup changed from {popup_before} to {popup_after})")
                                break

                            # Check 6: Was the DOM modified?
                            current_dom_hash = hash(str(self.get_current_DOM()))
                            if initial_dom_hash != current_dom_hash:
                                click_verified = True
                                skip_focus_retry = False
                                logger().debug("  [OK] Click verified: DOM modified")
                                break

                            # Check 7: Did the element lose focus?
                            current_active = self.switch_to_active_element()
                            if current_clicked_element is not None and current_active and current_active != current_clicked_element:
                                click_verified = True
                                skip_focus_retry = False
                                logger().debug("  [OK] Click verified: element lost focus")
                                break

                        except Exception as e:
                            # Element may have disappeared (also indicates success)
                            logger().debug("  [OK] Click verified: element no longer exists")
                            click_verified = True
                            break

                    # Check 5: False-positive guard — if a previous check "verified" the
                    # click but the container ID is still the same as before AND the button
                    # still carries the 'focus' CSS class (meaning it was only focused /
                    # selected, not actually pressed), downgrade the verification so the
                    # outer retry loop will attempt the click again.
                    if click_verified and initial_container_id and not skip_focus_retry:
                        try:
                            current_container_guard = self.get_current_container()
                            current_id_guard = (
                                current_container_guard.attrs.get('id')
                                if current_container_guard and 'id' in current_container_guard.attrs
                                else None
                            )
                            if current_id_guard == initial_container_id:
                                btn_element = soup_element() if callable(soup_element) else soup_element
                                if btn_element is not None:
                                    btn_class = btn_element.get_attribute('class') or ''
                                    button_text_after = btn_element.text.strip()
                                    if 'focus' in btn_class.split() and button_text_before == button_text_after:
                                        click_verified = False
                                        logger().debug(
                                            f"  [WARN] Button '{button}' still has 'focus' class and "
                                            f"container ID unchanged ({initial_container_id}) — "
                                            f"false-positive detected on attempt {click_attempt}, retrying..."
                                        )
                        except Exception:
                            pass

                    if not click_verified:
                        logger().warning(f"  [WARN] Click on '{button}' had no detectable effect on attempt {click_attempt}")
                        time.sleep(0.5)

                current_container = self.get_current_container()
                current_container_id = current_container.attrs.get('id') if current_container and 'id' in current_container.attrs else 'unknown'
                logger().debug(f"Container after click '{button}': {current_container_id} / tag={current_container.name if current_container else None} ")
                if current_container_id == 'unknown':
                    self.get_current_container_without_filter()

                if not click_verified:
                    logger().warning(f"  [WARN] Click on '{button}' may not have been effective after {click_attempt} attempts (recaptured={recaptured}). Continuing execution...")

            if sub_item and ',' not in sub_item:
                logger().info(f"Clicking on {sub_item}")
                if self._get_webapp_version() and self._get_webapp_version().split('-')[0] >= "4.6.4":
                    self.tmenu_out_iframe = True

                soup_objects_filtered = None
                while (time.time() < endtime and not soup_objects_filtered):
                    if button == self.language.other_actions:
                        self.wait_element_timeout(term=".tmenupopupitem, wa-menu-popup", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body", check_error=False)

                    soup_objects = self.web_scrap(term=sub_item, scrap_type=enum.ScrapType.MIXED,
                                                  optional_term=".tmenupopupitem, wa-menu-popup", main_container="body",
                                                  check_error=check_error, second_term='wa-menu-popup-item')
                    if soup_objects:
                        soup_objects_filtered = self.filter_is_displayed(soup_objects)

                if soup_objects_filtered:
                    if self.webapp_shadowroot():
                        EC.element_to_be_clickable(soup_objects_filtered[0])
                    else:
                        contents = list(map(lambda x: x.contents, soup_objects_filtered))
                        soup_objects_filtered = next(iter(
                            list(filter(lambda x: x[0].text.strip().lower() == sub_item.strip().lower(), contents))),
                            None)
                        soup_element = lambda: self.soup_to_selenium(soup_objects_filtered[0])
                        self.wait_until_to(expected_condition="element_to_be_clickable",
                                           element=soup_objects_filtered[0],
                                           locator=By.XPATH)

                    self.click(soup_element()) if not self.webapp_shadowroot() else self.click(soup_objects_filtered[0])
                    self.tmenu_out_iframe = False
                else:

                    result = False
                    self.tmenu_out_iframe = False

                    soup_objects = self.web_scrap(term=button, scrap_type=enum.ScrapType.MIXED, optional_term=term_button, main_container = self.containers_selectors["SetButton"], check_error=check_error)

                    if isinstance(soup_objects, list):
                        soup_objects = list(filter(lambda x: self.element_is_displayed(x), soup_objects ))

                    if soup_objects and len(soup_objects) - 1 >= position:
                        if  type(soup_objects[position]) == Tag:
                            soup_element = lambda : self.soup_to_selenium(soup_objects[position])
                        else:
                            soup_element = lambda : soup_objects[position]
                    else:
                        self.log_error(f"Couldn't find element {button}")

                    self.scroll_to_element(soup_element())#posiciona o scroll baseado na height do elemento a ser clicado.
                    self.set_element_focus(soup_element())
                    if not self.webapp_shadowroot():
                        self.wait_until_to( expected_condition = "element_to_be_clickable", element = soup_objects[position], locator = By.XPATH )
                    self.send_action(self.click, soup_element)

                    result  = self.click_sub_menu(sub_item)

                    if not result:
                        self.log_error(f"Couldn't find element {sub_item}")
                    else:
                        return

            elif ',' in sub_item:
                list_sub_itens = sub_item.split(',')
                filtered_sub_itens = list(map(lambda x: x.strip(), list_sub_itens))
                sucess = self.click_sub_menu(filtered_sub_itens)
                if not sucess:
                    self.log_error(f"Couldn't find element {sub_item}")

            buttons = [self.language.Ok, self.language.confirm, self.language.finish,self.language.save, self.language.exit, self.language.next, "x"]

            buttons_filtered = list(map(lambda x: x.lower(), buttons))

            if button.lower() in buttons_filtered:

                if self.used_ids:
                    self.used_ids = self.pop_dict_itens(self.used_ids, id_container)

                elif self.grid_counters:
                    self.grid_counters = {}

            if button == self.language.save and id_parent_element in self.get_enchoice_button_ids(layers):
                self.wait_element_timeout(term="", scrap_type=enum.ScrapType.MIXED, optional_term="[style*='fwskin_seekbar_ico']", timeout=10, step=0.1, check_error=False, main_container="body")
                self.wait_element_timeout(term="", scrap_type=enum.ScrapType.MIXED, presence=False, optional_term="[style*='fwskin_seekbar_ico']", timeout=10, step=0.1, check_error=False, main_container="body")
            elif not self.webapp_shadowroot() and button == self.language.confirm and id_parent_element in self.get_enchoice_button_ids(layers):
                self.wait_element_timeout(term=".tmodaldialog", scrap_type=enum.ScrapType.CSS_SELECTOR, position=layers + 1, main_container="body", timeout=10, step=0.1, check_error=False)

        except ValueError as error:
            logger().exception(str(error))
            logger().exception(f"Button {button} could not be located.")
        except AssertionError:
            raise
        except Exception as error:
            logger().exception(str(error))

        if self.config.smart_test or self.config.debug_log:
            logger().debug(f"***System Info*** After Clicking on button:")
            system_info()

        self.reset_container_position()


    def recapture_setbutton_element(self, button, term_button, position, check_error=True):
        """
        [Internal]

        Re-captures the SetButton target element using the same capture logic as the
        initial capture in :meth:`SetButton` (respecting ``webapp_shadowroot()``,
        ``restore_zoom``, ``position`` and ``element_is_displayed`` filtering, with the
        fallback without ``filter_blocked_containers``).

        This is used by ``SetButton`` when the initial single capture may have grabbed a
        stale element from the previous container during a screen transition. After the
        transition completes the container is already updated, so recapturing returns the
        correct element.

        :return: Tuple ``(soup_element, restore_zoom)``. ``soup_element`` is a Selenium
                 element (or ``None`` when not found) and ``restore_zoom`` indicates that a
                 zoom-out was applied to make the element visible.
        :rtype: tuple
        """
        soup_element = None
        restore_zoom = False
        try:
            if self.webapp_shadowroot():
                next_button = self.get_shadowroot_button(button, term_button, position, check_error)
                if next_button:
                    soup_element = self.soup_to_selenium(next_button) if type(next_button) == Tag else next_button
                    if soup_element is not None:
                        self.scroll_to_element(soup_element)
                        soup_element = soup_element if self.element_is_displayed(soup_element) else None
                        if soup_element is None and next_button is not None:
                            bodySoup = self.get_current_DOM().select('body')
                            self.driver.execute_script("arguments[0].style.cssText+='transform: scale(0.8)';", self.soup_to_selenium(bodySoup[0]))
                            soup_element = self.soup_to_selenium(next_button) if type(next_button) == Tag else next_button
                            soup_element = soup_element if self.element_is_displayed(soup_element) else None
                            restore_zoom = True
            else:
                soup_objects = self.web_scrap(term=button, scrap_type=enum.ScrapType.MIXED, optional_term="button, .thbutton", main_container=self.containers_selectors["SetButton"], check_error=check_error)
                if isinstance(soup_objects, list):
                    soup_objects = list(filter(lambda x: self.element_is_displayed(x), soup_objects))
                if soup_objects and len(soup_objects) - 1 >= position:
                    self.wait_until_to(expected_condition="element_to_be_clickable", element=soup_objects[position], locator=By.XPATH, timeout=True)
                    soup_element = self.soup_to_selenium(soup_objects[position])
        except Exception as e:
            logger().debug(f"Recapture of button '{button}' failed: {e}")
            soup_element = None
        return soup_element, restore_zoom


    def capture_screen_state(self):
        """
        [Internal]

        Captura o estado atual da tela para permitir a validação de uma
        transição após uma ação (por exemplo, um clique).

        Este método é genérico e não contém regras específicas de Program,
        SetButton ou qualquer outra ação. Ele apenas coleta os mesmos sinais
        utilizados pela verificação de clique do SetButton, para que possam
        ser comparados antes e depois da ação.

        :return: Snapshot do estado atual da interface.
        :rtype: dict

        Usage:

        >>> # Calling the method:
        >>> state_before = self.capture_screen_state()
        """

        state = {
            "container_id": None,
            "container_tag": None,
            "container_texts": [],
            "dataframe": None,
            "grids": None,
            "rows": [],
            "rows_box_state": [],
            "dialog_layers": 0,
            "popup_layers": 0,
            "dom_hash": None,
            "active_element": None,
        }

        current_container = self.get_current_container()

        # Mesma regra do SetButton: o container precisa possuir 'id'. Caso não
        # possua, refaz a busca sem filtrar containers bloqueados e utiliza
        # efetivamente o retorno dessa nova busca.
        if not current_container:
            current_container = self.get_current_container_without_filter()

        if (hasattr(current_container, "attrs") and "id" in current_container.attrs):
            state["container_id"] = current_container.attrs["id"]
            state["container_tag"] = current_container.name

        state["container_texts"] = self.get_current_container_texts()
        state["dom_hash"] = hash(str(self.get_current_DOM()))

        dataframe, grids = self.grid_dataframe(
            grid_number=0,
            wait=False,
            check_error=False,
            current_container=True,
            throw_error=False,
        )

        state["dataframe"] = dataframe
        state["grids"] = grids

        if grids:
            rows = self.execute_js_selector("tr", self.soup_to_selenium(grids))
            state["rows"] = rows or []
            if rows:
                state["rows_box_state"] = list(
                    map(lambda row: self.get_row_divs_style(row), rows)
                )

        state["dialog_layers"] = self.check_layers(
            ".tmodaldialog, wa-dialog, wa-message-box, .ui-dialog"
        )
        state["popup_layers"] = self.check_layers(
            ".tmenupopupitem, wa-menu-popup"
        )
        state["active_element"] = self.switch_to_active_element()

        return state

    def has_screen_transition(self, state_before, clicked_element):
        """
        [Internal]

        Verifica se uma ação produziu uma transição de tela, comparando o
        estado capturado antes da ação (``state_before``) com o estado atual
        (capturado internamente por :meth:`capture_screen_state`).

        A sequência das verificações reproduz a ordem já validada pela
        verificação de clique do SetButton:

        1. Container mudou;
        2. Textos do container mudaram;
        3. Grids mudaram (estrutura, conteúdo ou estado das linhas);
        4. Dialogs/modais mudaram;
        5. Popups mudaram;
        6. DOM mudou;
        7. Elemento clicado perdeu o foco.

        :param state_before: Snapshot retornado por :meth:`capture_screen_state`
                             antes da ação.
        :type state_before: dict
        :param clicked_element: Elemento Selenium que recebeu a ação.
        :type clicked_element: selenium.webdriver.remote.webelement.WebElement

        :return: Motivo da transição detectada; string vazia quando não houve
                 transição; ou None quando não foi possível avaliar (exceção).
        :rtype: str or None

        Usage:

        >>> # Calling the method:
        >>> reason = self.has_screen_transition(state_before, element())
        """

        state_after = self.capture_screen_state()

        try:
            # Check 1: container mudou?
            if (
                state_before["container_id"]
                and state_after["container_id"]
                and state_before["container_id"] != state_after["container_id"]
            ):
                logger().debug("  [OK] Click verified: container changed")
                return "container changed"

            # Check 2: textos do container mudaram?
            if state_before["container_texts"] != state_after["container_texts"]:
                logger().debug("  [OK] Click verified: container text changed")
                return "container text changed"

            # Check 3: grids mudaram?
            if state_before["grids"] or state_after["grids"]:
                grid_structure_changed = (
                    str(state_before["grids"]) != str(state_after["grids"])
                )
                dataframe_changed = not state_before["dataframe"].equals(
                    state_after["dataframe"]
                )
                rows_box_state_after = list(
                    map(
                        lambda row: self.get_row_divs_style(row),
                        state_before["rows"],
                    )
                )
                rows_state_changed = (
                    state_before["rows_box_state"] != rows_box_state_after
                )

                if grid_structure_changed or dataframe_changed or rows_state_changed:
                    logger().debug("  [OK] Click verified: Grids changed")
                    return "grids changed"

            # Check 4: dialogs/modais mudaram?
            if state_before["dialog_layers"] != state_after["dialog_layers"]:
                logger().debug(
                    "  [OK] Click verified: dialog layers changed "
                    f"(from {state_before['dialog_layers']} to {state_after['dialog_layers']})"
                )
                return "dialog layers changed"

            # Check 5: popups mudaram?
            if state_before["popup_layers"] != state_after["popup_layers"]:
                logger().debug(
                    "  [OK] Click verified: popup layers changed "
                    f"(from {state_before['popup_layers']} to {state_after['popup_layers']})"
                )
                return "popup layers changed"

            # Check 6: DOM mudou?
            if state_before["dom_hash"] != state_after["dom_hash"]:
                logger().debug("  [OK] Click verified: DOM modified")
                return "DOM modified"

            # Check 7: elemento clicado perdeu o foco?
            if (
                clicked_element is not None
                and state_after["active_element"]
                and state_after["active_element"] != clicked_element
            ):
                logger().debug("  [OK] Click verified: element lost focus")
                return "element lost focus"

        except Exception:
            # Não foi possível avaliar a transição (ex.: elemento stale).
            # Retorna None para sinalizar estado indeterminado, distinto de ""
            # (sem transição) e de um motivo (transição confirmada).
            logger().debug("  [WARN] Could not evaluate screen transition")
            return None

        return ""

    def is_strong_transition(self, transition_reason):
        """
        [Internal]

        Indica se o motivo retornado por :meth:`has_screen_transition`
        representa uma transição forte (mudança estrutural de tela) e não um
        sinal fraco (apenas DOM alterado ou perda de foco), ausência de
        transição (``""``) ou estado indeterminado (``None``).

        :param transition_reason: Valor retornado por :meth:`has_screen_transition`.
        :type transition_reason: str or None

        :return: True apenas quando o motivo for uma transição forte.
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> reason = self.has_screen_transition(state_before, element())
        >>> if self.is_strong_transition(reason):
        ...     ...
        """

        weak_reasons = ("DOM modified", "element lost focus")
        return bool(transition_reason) and transition_reason not in weak_reasons

    def get_current_container_texts(self):
        """This method returns a list of all texts from current container descendents
        """
        self.reset_container_position()
        current_container = self.get_current_container()
        if current_container:
            # get caption text elements
            caption_elements = current_container.find_all(caption=True)
            elements_displayed = self.filter_is_displayed(caption_elements)
            texts = [x.get('caption') for x in elements_displayed]

            # get multiget text elements
            contexttext_elements = current_container.find_all(contexttext=True)
            contexttext_displayed = self.filter_is_displayed(contexttext_elements)
            texts += [x.get('contexttext') for x in contexttext_displayed]

            return texts


    def reset_container_position(self):
        current_container = self.get_current_container()
        if not current_container:
            logger().debug("reset_container_position: Current container not found.")
            return
        panels = current_container.select('wa-panel')
        displayeds_panels = list(filter(lambda x: self.element_is_displayed(x), panels))
        if displayeds_panels:
            panel_filtred = next(iter(displayeds_panels),None)
            self.scroll_to_element(self.soup_to_selenium(panel_filtred))


    def set_button_character(self, term, position=1, check_error=True):
        """
        [Internal]
        """

        position -= 1
        button = None

        self.wait_element(term=term, position=position, check_error=check_error, main_container=self.containers_selectors["AllContainers"])

        endtime = time.time() + self.config.time_out

        while time.time() < endtime and not button:
            
            container = self.get_current_container()

            buttons = container.select('button')

            buttons_displayed = list(filter(lambda x: self.element_is_displayed(x), buttons))

            filtered_button = list(filter(lambda x: x.text.strip().lower() == term.strip().lower(), buttons_displayed))

            if filtered_button and len(filtered_button) - 1 >= position:
                button = filtered_button[position]
            
            element = self.soup_to_selenium(button)

            self.scroll_to_element(element)
            self.wait_until_to(expected_condition="element_to_be_clickable", element=button, locator=By.XPATH)
            self.click(element)

    def set_button_x(self, position=1, check_error=True):
        """
        [Internal]

        Finds and clicks the close button ("X") of a modal dialog.

        :param position: Position of the close button when multiple are present. - **Default:** 1
        :type position: int
        :param check_error: Whether to check for errors after clicking. - **Default:** True
        :type check_error: bool
        """
        endtime = self.config.time_out/2
        if self.webapp_shadowroot():
            term_button = f"wa-dialog[title*={self.language.warning}], wa-button[icon*='fwskin_delete_ico'], wa-button[style*='fwskin_delete_ico'], wa-image[src*='fwskin_modal_close.png'], wa-dialog"
        else:
            term_button = ".ui-button.ui-dialog-titlebar-close[title='Close'], img[src*='fwskin_delete_ico.png'], img[src*='fwskin_modal_close.png']"

        position -= 1
        wait_button = self.wait_element_timeout(term=term_button, scrap_type=enum.ScrapType.CSS_SELECTOR, timeout=endtime, position=position, check_error=check_error)

        if wait_button:
            soup = self.get_current_container()
            if hasattr(soup, 'attrs') and 'title' in soup.attrs and f'{self.language.warning}' in soup.attrs['title']:
                soup = self.get_current_DOM()
        else:
            soup = self.get_current_DOM()

        close_list = soup.select(term_button)
        if not close_list:
            soup = self.get_current_DOM()
            close_list = soup.select(term_button)

        if not close_list:
            self.log_error(f"Element not found")
        if len(close_list) < position + 1:
            self.log_error(f"Element x position: {position} not found")
        if position == 0:
            element_soup = close_list.pop()
        else:
            element_soup = close_list.pop(position)
        element_selenium = self.soup_to_selenium(element_soup)
        if self.webapp_shadowroot():
            header = self.execute_js_selector('wa-dialog-header', element_selenium, get_all=False)
            x_button = self.execute_js_selector("button[class~=button-close]", header, get_all=False)
            if x_button:
                element_selenium = x_button

        self.scroll_to_element(element_selenium)
        self.wait_until_to(expected_condition="element_to_be_clickable", element=element_soup, locator=By.XPATH)

        self.send_action(action=self.click, element=lambda : element_selenium)


    def click_sub_menu(self, filtered_sub_itens):
        """
        [Internal]

        Clicks on the sub menu of buttons. Returns True if succeeded.
        Internal method of SetButton.

        :param filtered_sub_itens: The menu item that should be clicked.
        :type filtered_sub_itens: str

        :return: Boolean if click was successful.
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> self.click_sub_menu("Process")
        """

        regex = r"(<[^>]*>)?"


        selector = '.dict-tmenuitem' if self.webapp_shadowroot() else '.tmenupopup.active'
        if self._get_webapp_version() and self._get_webapp_version().split('-')[0] >= "4.6.4":
            self.driver.switch_to.default_content()

        content = self.driver.page_source
        soup = BeautifulSoup(content,"html.parser")

        if isinstance(filtered_sub_itens, list):
            sub_item = filtered_sub_itens[len(filtered_sub_itens) - 1]
            if self.webapp_shadowroot():
                parent_id = next(filter(lambda x: re.sub(regex, '', x.get('caption')).strip() == filtered_sub_itens[-2], soup.select(selector)), None)
                if parent_id:
                    parent_id = parent_id.get('id')
                    menu_id = next(filter(lambda x: re.sub(regex, '', x.get('caption')).strip() == sub_item and x.parent.get('id') == parent_id, soup.select(selector)), None)
                    if menu_id:
                        menu_id = menu_id.get('id')
            else:
                menu_id = self.zindex_sort(soup.select(selector), True)[0].attrs["id"]
        else:
            if self.webapp_shadowroot():
                menu_id = next(filter(lambda x: re.sub(regex, '', x.get('caption')).strip() == filtered_sub_itens, soup.select(selector)), None)
                if menu_id:
                    menu_id= menu_id.get('id')
            else:
                menu_id = self.zindex_sort(soup.select(selector), True)[0].attrs["id"]

        menu = self.driver.find_element(By.ID, menu_id)

        if self.webapp_shadowroot():
            class_selector = '.dict-tmenuitem'
            item = menu
        else:
            class_selector = ".tmenupopupitem"
            menu_itens = menu.find_elements(By.CSS_SELECTOR, class_selector)

            result = self.find_sub_menu_text(sub_item, menu_itens)

            item = ""
            if result[1]:
                item = self.find_sub_menu_child(sub_item, result[1])
            elif result[0]:
                item = result[0]

            else:
                return False

        if item:
            self.scroll_to_element(item)
            time.sleep(0.5)
            self.click(item)
            return True
        else:
            return False

    def find_sub_menu_child(self, sub_item, containers):
        """
        [Internal]

        Finds the menu item inside child menu layers.

        :param sub_item: The menu item that should be clicked.
        :type sub_item: str
        :param containers: The menu itens of the current layer that have children.
        :type containers: List of Beautiful Soup objects

        :return: The item that was found. If None was found, it returns an empty string.
        :rtype: Selenium object

        Usage:

        >>> # Calling the method:
        >>> item = self.find_sub_menu_child("Process", container_list)
        """
        item = ""
        for child in containers:

            child_id = child.get_attribute("id")
            old_class = self.driver.execute_script("return document.querySelector('#{}').className".format(child_id))
            new_class = old_class + " highlighted expanded, highlight expanded"
            self.driver.execute_script("document.querySelector('#{}').className = '{}'".format(child_id, new_class))

            child_itens = child.find_elements(By.CSS_SELECTOR, ".tmenupopupitem")
            result = self.find_sub_menu_text(sub_item, child_itens)

            if not result[0] and result[1]:
                item = self.find_sub_menu_child(sub_item, result[1])
            else:
                item = result[0]
                if item:
                    break
                self.driver.execute_script("document.querySelector('#{}').className = '{}'".format(child_id, old_class))

        return item

    def find_sub_menu_text(self, menu_item, current_itens):
        """
        [Internal]

        Returns a tuple containing a possible match of a menu item among the current itens.
        If none was found it will be an empty string.

        The second position will contain the itens that have children itens.
        If none has children itens, it will be an empty list.

        :param menu_item: The menu item that should be clicked.
        :type menu_item: str
        :param current_item: The menu itens in the current layer.
        :type current_item: List of Selenium objects.

        :return: Tuple containing a possible match of a menu item and the itens that have children itens.
        :rtype: Tuple (selenium object, list of selenium objects)

        Usage:

        >>> # Calling the method:
        >>> result = self.find_sub_menu_text(item, child_itens)
        """
        submenu = ""
        containers = []
        for child in current_itens:
            if "container" in child.get_attribute("class"):
                containers.append(child)
            elif child.text.lower().rstrip() == menu_item.lower().rstrip():
                submenu = child

        return (submenu, containers)

    def SetBranch(self, branch):
        """
        Chooses the branch on the branch selection screen.

        :param branch: The branch that would be chosen.
        :type branch: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetBranch("D MG 01 ")
        """
        logger().info(f"Setting branch: {branch}.")

        if self.webapp_shadowroot():
            term = '.dict-tpanel'
        else:
            term = "[style*='fwskin_seekbar_ico']"
        self.wait_element(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR, position=2, main_container="body")
        Ret = self.fill_search_browse(branch, self.get_search_browse_elements())
        if Ret:
            self.SetButton('OK')

    def WaitHide(self, string, timeout=None, throw_error=True, match_case=False):
        """
        Search string that was sent and wait hide the element.

        :param string: String that will hold the wait.
        :type string: str
        :param timeout: Maximum time in seconds to wait. - **Default:** 1200
        :type timeout: int
        :param throw_error: If True, raises an error when the element is not hidden within timeout. - **Default:** True
        :type throw_error: bool
        :param match_case: Whether to match case when searching the string. - **Default:** False
        :type match_case: bool

        Usage:

        >>> # Calling the method:
        >>> oHelper.WaitHide("Processing")
        """
        logger().info("Waiting Hide...")

        if not timeout:
            timeout = 1200

        endtime = time.time() + timeout
        while(time.time() < endtime):

            element = None
            element = self.web_scrap(term=string, scrap_type=enum.ScrapType.MIXED,
                                     optional_term=".tsay, .tgroupbox, wa-text-view",
                                     main_container=self.containers_selectors["AllContainers"],
                                     check_help=False, match_case=match_case)

            if not element:
                return
            if endtime - time.time() < 1180:
                time.sleep(0.5)

        if not throw_error:
            return False
        else:
            self.log_error(f"Element {string} not found")

    def WaitShow(self, string, timeout=None, throw_error=True, match_case=False):
        """
        Search string that was sent and wait show the elements.

        :param string: String that will hold the wait.
        :type string: str
        :param timeout: Maximum time in seconds to wait. - **Default:** 1200
        :type timeout: int
        :param throw_error: If True, raises an error when the element is not shown within timeout. - **Default:** True
        :type throw_error: bool
        :param match_case: Whether to match case when searching the string. - **Default:** False
        :type match_case: bool

        Usage:

        >>> # Calling the method:
        >>> oHelper.WaitShow("Processing")
        """
        logger().info(f"Waiting show text '{string}'...")

        if not timeout:
            timeout = 1200

        optional_term = ".tsay, .tgroupbox, wa-text-view, .po-page-header-title, po-tag"
        main_container = self.containers_selectors["AllContainers"]
        twebview = False

        endtime = time.time() + timeout
        while(time.time() < endtime):

            element = None

            element = self.web_scrap(term=string, scrap_type=enum.ScrapType.MIXED,
                                     optional_term=optional_term, main_container=main_container,
                                     check_help=False, match_case=match_case, twebview=twebview)

            if element:
                logger().info(f"Text found! ")
                return True

            if endtime - time.time() < 1180:
                time.sleep(0.5)

            # Variable to search for the element with and without the twebview in each iteration of the loop.
            twebview = not twebview

        if not throw_error:
            return False
        else:
            self.log_error(f"Element {string} not found")

    def _wait_processing_stable(self, itens, timeout, match_case=False, stable_time=3):
        """
        [Internal]
        
        Waits for a processing element to disappear with stability check.
        Handles processes that "blink" (disappear and reappear).
        
        :param itens: Text of the processing element to wait for
        :type itens: str
        :param timeout: Maximum time to wait
        :type timeout: int
        :param match_case: Whether to match case - **Default:** False
        :type match_case: bool
        :param stable_time: Time in seconds the element must remain absent - **Default:** 5
        :type stable_time: int
        
        Usage:
        
        >>> # Calling the method:
        >>> self._wait_processing_stable("Processing", 1200)
        """
        endtime = time.time() + timeout
        
        while time.time() < endtime:
            element_hidden = self.WaitHide(itens, timeout=stable_time, throw_error=False, match_case=match_case)
            
            if element_hidden is not False:
                element_reappeared = self.WaitShow(itens, timeout=stable_time, throw_error=False, match_case=match_case)
                
                if not element_reappeared:
                    logger().info(f"Processing '{itens}' completed and stable")
                    return
                else:
                    logger().debug(f"Processing '{itens}' reappeared, waiting again...")
            else:
                time.sleep(0.5)

    def WaitProcessing(self, itens, timeout=None, match_case=False, stable_time=3):
        """
        Uses WaitShow and WaitHide to Wait a Processing screen

        :param itens: List of itens that will hold the wait.
        :type itens: str
        :param timeout: Maximum time to wait in seconds - **Default:** 1200
        :type timeout: int
        :param match_case: Whether to match case - **Default:** False
        :type match_case: bool
        :param stable_time: Time in seconds the element must remain absent - **Default:** 5
        :type stable_time: int

        Usage:

        >>> # Calling the method (legacy behavior):
        >>> oHelper.WaitProcessing("Processing")
        >>> #--------------------------------------------------
        >>> # Calling the method with custom stable time:
        >>> oHelper.WaitProcessing("Processing", stable_time=10)
        """
        if not timeout:
            timeout = 1200

        self.WaitShow(itens, timeout, throw_error=False, match_case=match_case)

        self._wait_processing_stable(itens, timeout, match_case=match_case, stable_time=stable_time)


    def SetTabEDAPP(self, table):
        """
        Chooses the table on the generic query (EDAPP).

        :param table: The table that would be chosen.
        :type table: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetTabEDAPP("AAB")
        """
        try:
            logger().debug('Filling EDAPP...')
            table       = table.lower().strip()
            column_item = None

            self.wait_element(term=f"[name$='cPesq']", scrap_type=enum.ScrapType.CSS_SELECTOR)
            field   = self.get_field("cPesq", name_attr=True)
            element = lambda: self.driver.find_element(By.XPATH, xpath_soup(field))
            endtime = time.time() + self.config.time_out / 2
            while time.time() < endtime and not column_item:
                self.click(element(), click_type=enum.ClickType.ACTIONCHAINS)
                self.send_keys(element(), table)
                self.send_keys(element(), Keys.ENTER)
                self.wait_blocker()
                rows = self.get_grid_content(0, '.dict-twbrowse')
                for row in rows:
                    columns     = self.driver.execute_script("return arguments[0].querySelectorAll('td')", row)
                    column_item = next(iter(filter(lambda x: x.text.lower().strip() == table, columns)),None)
                    if column_item:
                        self.send_action(action=self.click, element=lambda: row)
                        break
            self.SetButton("Ok")
        except:
            logger().exception("Search field could not be located.")

    def ClickFolder(self, folder_name, position):
        """
        Clicks on folder elements on the screen.

        :param folder_name: Which folder item should be clicked.
        :type folder_name: str
        :param position: In case of two or more folders with the same name in the screen, you could choose by position in order
        :type position: int

        Usage:

        >>> # Calling the method:
        >>> oHelper.ClickFolder("Folder1")
        >>> # Second folder named as Folder1 in the same screen
        >>> oHelper.ClickFolder("Folder1", position=2)
        """

        logger().info(f"Clicking on folder: {folder_name}")

        self.wait_blocker()

        if self.webapp_shadowroot():
            term = '.dict-tfolder, wa-tab-page'
            bt_term = ".dict-tfolder"
        else:
            term = '.tfolder.twidget, .button-bar a'
            bt_term = ".button-bar a"

        element = ""
        position -= 1

        if self.current_wa_tab_view_id() == self.last_wa_tab_view_input_id:
            self.displayed_label_on_screen(label=folder_name, selector='wa-tab-button')

        self.wait_element(term=folder_name, scrap_type=enum.ScrapType.MIXED, optional_term=term, second_term='wa-tab-button')

        endtime  = time.time() + self.config.time_out
        half_config_timeout = time.time() + self.config.time_out / 2


        while(time.time() < endtime and not element):
            if self.webapp_shadowroot():
                panels_filtered = self.web_scrap(term=folder_name, scrap_type=enum.ScrapType.MIXED, optional_term=bt_term ,main_container = self.containers_selectors["GetCurrentContainer"], second_term='wa-tab-button')
            else:
                panels = self.web_scrap(term=bt_term, scrap_type=enum.ScrapType.CSS_SELECTOR,main_container = self.containers_selectors["GetCurrentContainer"])
                panels_filtered = self.filter_is_displayed(list(filter(lambda x: x.text == folder_name, panels)))

                if time.time() >= half_config_timeout:
                    panels_filtered = list(filter(lambda x: x.text == folder_name, panels))

            if panels_filtered:
                if self.webapp_shadowroot():
                    self.scroll_to_element(panels_filtered[position])

                if position > 0:
                    panel = panels_filtered[position] if position < len(panels_filtered) else None
                else:
                    while isinstance(panels_filtered, list):
                        panels_filtered = next(iter(panels_filtered), None)
                    panel = panels_filtered

                element = self.soup_to_selenium(panel) if panel and not self.webapp_shadowroot() else panel

                if element:
                    self.scroll_to_element(element)#posiciona o scroll baseado na height do elemento a ser clicado.
                    self.set_element_focus(element)
                    time.sleep(1)
                    self.driver.execute_script("arguments[0].click()", element)

        if not element:
            self.log_error("Couldn't find panel item.")

    def displayed_label_on_screen(self, label, selector):
        """
        [Internal]

        Checks if a label with the given text is displayed on screen and scrolls to it if necessary.

        :param label: The label text to search for.
        :type label: str
        :param selector: CSS selector for the element type to search.
        :type selector: str
        """
        element_is_displayed = False

        selector_list = self.get_container_selector(selector)

        filtered_label = self.filter_label_by_selector(label=label, selector=selector_list)

        if filtered_label:
            element_is_displayed = self.element_is_displayed(filtered_label)

            if not element_is_displayed:
                active_element = next(iter(filter(lambda x: 'active' in x.attrs, selector_list)), None)
                element = lambda: self.soup_to_selenium(active_element)
                self.scroll_to_element(element=element())
            
    def filter_label_by_selector(self, label, selector):
        """
        [Internal]

        Finds the first element in the selector list whose text or caption matches the given label.

        :param label: The label text to search for.
        :type label: str
        :param selector: List of BeautifulSoup or Selenium elements to search within.
        :type selector: list

        :return: The first matching element, or None if not found.
        :rtype: BeautifulSoup object or None
        """
        label = label.lower().strip()

        return next(iter(list(filter(lambda x: x.text.lower().strip() == label or x.attrs.get('caption', '').lower().strip() == label, selector))), None)

    def ClickBox(self, fields="", content_list="", select_all=False, grid_number=1, itens=False):
        """
        Clicks on Checkbox elements of a grid.

        :param fields: Comma divided string with values that must be checked, combine with content_list.
        :type fields: str
        :param content_list: Comma divided string with values that must be checked. - **Default:** "" (empty string)
        :type content_list: str
        :param select_all: Boolean if all options should be selected. - **Default:** False
        :type select_all: bool
        :param grid_number: Which grid should be used when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int
        :param itens: Bool parameter that click in all itens based in the field and content reference.
        :type itens: bool

        Usage:

        >>> # Calling the method to select a specific checkbox:
        >>> oHelper.ClickBox("Branch", "D MG 01 ")
        >>> #--------------------------------------------------
        >>> # Calling the method to select multiple checkboxes:
        >>> oHelper.ClickBox("Branch", "D MG 01 , D RJ 02")
        >>> #--------------------------------------------------
        >>> # Calling the method to select all checkboxes:
        >>> oHelper.ClickBox("Branch", select_all=True)
        >>> #--------------------------------------------------
        >>> # Calling the method to performe click based in 2 fields and contens:
        >>> test_helper.ClickBox('Numero da SC, Item da SC', 'COM068, 0001')
        >>> #--------------------------------------------------
        >>> # Calling the method to click in all itens with this reference:
        >>> test_helper.ClickBox('Numero da SC', 'COM068', itens=True)
        """

        logger().info(f"ClickBox - Clicking on {content_list}")
        self.wait_blocker()
        grid_number -= 1
        if not select_all:
            fields = list(map(lambda x: x.strip(), fields.split(',')))
            content_list = list(map(lambda x: x.strip(), content_list.split(',')))

            if len(fields) == 2 and len(content_list) == 2:
                self.click_box_dataframe(*fields, *content_list, grid_number=grid_number)
            elif len(fields) == 1 and len(content_list) == 2:
                self.click_box_dataframe(first_column=fields, first_content=content_list[0], second_content=content_list[1], grid_number=grid_number)
            elif len(fields) == 1:
                self.click_box_dataframe(first_column=fields[0], first_content=content_list[0], grid_number=grid_number, itens=itens)

        if select_all:
            optional_term = "wa-button" if self.webapp_shadowroot() else "label span"
            self.wait_element_timeout(term=self.language.invert_selection, scrap_type=enum.ScrapType.MIXED, optional_term=optional_term)

            grid = self.get_grid(grid_number)

            is_select_all_button = self.element_exists(term=self.language.invert_selection, scrap_type=enum.ScrapType.MIXED, optional_term=optional_term)

            if is_select_all_button:
                self.wait_element(term=self.language.invert_selection, scrap_type=enum.ScrapType.MIXED, optional_term=optional_term)
                element = next(iter(self.web_scrap(term=self.language.invert_selection, scrap_type=enum.ScrapType.MIXED, optional_term=optional_term)), None)

                if element:
                    box = lambda: element
                    self.click(box())

            else:
                success = False
                endtime = time.time() + self.config.time_out
                while time.time() < endtime and not success:
                    try:
                        th = self.execute_js_selector('th', self.soup_to_selenium(grid)) if self.webapp_shadowroot() else next(
                            iter(grid.select('th')))

                        if th:
                            first_cell = self.execute_js_selector('tr td div', self.soup_to_selenium(grid))
                            if first_cell:
                                current_box = lambda: next(iter(first_cell)).get_attribute('style')
                                before_box = current_box()
                                endtime = time.time() + self.config.time_out
                                while time.time() < endtime and current_box() == before_box:
                                    th_element = next(iter(th))
                                    th_element.click()
                                    success = current_box() != before_box
                            else:
                                logger().debug('ClickBox not first_cell condition')
                                th_element = next(iter(th))
                                th_element.click()
                                success = True # not maped yet
                    except:
                        pass
                if not success:
                    self.log_error("Couldn't find ClickBox item")

    def performing_click(self, element_bs4, click_type=1):
        """
        [Internal]

        Performs a click action on a grid element using the specified click type.

        :param element_bs4: BeautifulSoup or Selenium element to click.
        :param class_grid: CSS class of the grid containing the element.
        :type class_grid: str
        :param click_type: Numeric value representing the click method (1=ActionChains+dblclick, 2=double_click, 3=click+ENTER, 4=send_action). - **Default:** 1
        :type click_type: int
        """
        element = lambda: element_bs4

        self.set_element_focus(element())
        self.scroll_to_element(element())

        time.sleep(1)
        try:
            if click_type == 1:
                ActionChains(self.driver).move_to_element(element()).click(element()).perform()
                event = "var evt = document.createEvent('MouseEvents');\
                    evt.initMouseEvent('dblclick',true, false, window, 0, 0, 0, 0, 0, false, false, false, false, 0,null);\
                    arguments[0].dispatchEvent(evt);"
                self.driver.execute_script(event, element())
            elif click_type == 2:
                self.double_click(element(), click_type=enum.ClickType.ACTIONCHAINS)
            elif click_type == 3:
                self.click(element(), enum.ClickType.SELENIUM)
                ActionChains(self.driver).move_to_element(element()).send_keys(Keys.ENTER).perform()
            elif click_type == 4:
                self.send_action(action=self.double_click, element=element, wait_change=False)
        except:
            pass

    def move_to_next_grid_chunk(self, grid_local, previous_df, grid_number=0):
        sel_grid = self.soup_to_selenium(grid_local)
        first_element_focus = next(iter(self.execute_js_selector('tbody tr td', sel_grid)), None)

        if first_element_focus:
            self.click(first_element_focus, click_type=enum.ClickType.SELENIUM)

        ActionChains(self.driver).key_down(Keys.PAGE_DOWN).perform()
        self.wait_blocker()
        new_df, new_grid = self.grid_dataframe(grid_number=grid_number)
        changed = not new_df.equals(previous_df)
        return new_df, new_grid, changed
    
    def get_row_target_element(self, grid_local, row_index):
        sel_grid = self.soup_to_selenium(grid_local)
        tr_local = self.execute_js_selector('tbody > tr', sel_grid)
        if not tr_local or len(tr_local) - 1 < row_index:
            return None, None
        row_local = tr_local[row_index]
        elements_td = row_local.find_elements(By.CSS_SELECTOR, 'td')
        if not elements_td:
            return None, None
        target_td = next(iter(elements_td), None)
        second_td = elements_td[1] if len(elements_td) > 1 else target_td
        return target_td, second_td
    
    def find_matches_in_df(self, df_local, values):

        matches = []
        if df_local is None or df_local.empty:
            return matches
        
        first_column = values.get('first_column')
        second_column = values.get('second_column')
        first_content = values.get('first_content')
        second_content = values.get('second_content')
        itens = values.get('itens', False)

        if first_column and second_column:
            if first_column not in df_local.columns:
                return matches
            
            if second_column not in df_local.columns:
                return matches
            
            return list(df_local.loc[(df_local[first_column] == first_content) & (df_local[second_column] == second_content)].index.array)

        if first_column and (first_content and second_content):
            if not isinstance(first_column, list) or not first_column:
                return matches
            
            if first_column[0] not in df_local.columns:
                return matches
            
            return list(df_local.loc[(df_local[first_column[0]] == first_content) | (df_local[first_column[0]] == second_content)].index.array)

        if itens:
            matched_column_itens = next(iter(list(filter(lambda x: first_column.lower().strip() in x.lower().strip(), df_local.columns))), None)
            if not matched_column_itens:
                return matches
            
            return list(df_local.loc[(df_local[matched_column_itens] == first_content)].index.array)

        if first_column and first_content:
            matched_column = next(iter(list(filter(lambda x: first_column.lower().strip() in x.lower().strip(), df_local.columns))), None)
            if not matched_column:
                return matches

            first_column_values = df_local[matched_column].values
            first_column_formatted_values = list(map(lambda x: x.replace(' ', ''), first_column_values))
            content = next(iter(list(filter(lambda x: x == first_content.replace(' ', ''), first_column_formatted_values))), None)
            if content:
                matches.append(first_column_formatted_values.index(content))
                return [matches[0]]

            return matches

        return [0]

    def _refresh_element_td(self, grid_number=0, matches_values=None):

        self.wait_blocker()
                
        df, grid = self.grid_dataframe(grid_number=grid_number)
        index_number = self.find_matches_in_df(df, matches_values)
        if not index_number:
            return None, None
        index = int(index_number[0])
        element_refreshed, second_td = self.get_row_target_element(grid, index)
        if not element_refreshed:
            return None, None
        return element_refreshed, second_td

    def click_box_dataframe(self, first_column=None, second_column=None, first_content=None, second_content=None, grid_number=0, itens=False):
        """
        [Internal]

        Finds and checks a grid checkbox row based on column/content criteria using a DataFrame.

        :param first_column: Name of the first column to filter by.
        :type first_column: str
        :param second_column: Name of the second column to filter by (optional).
        :type second_column: str
        :param first_content: Expected value in the first column.
        :type first_content: str
        :param second_content: Expected value in the second column (optional).
        :type second_content: str
        :param grid_number: Index of the grid to use. - **Default:** 0
        :type grid_number: int
        :param itens: If True, clicks all rows matching the criteria. - **Default:** False
        :type itens: bool
        """
        success = False
        clicked_any = False
        reached_end = False
        matches_values = {
            "first_column":first_column,
            "second_column":second_column,
            "first_content":first_content,
            "second_content":second_content,
            "itens":itens
        }
        column_not_found = None
        term_layer = 'wa-dialog'
        
        self.set_grid_focus(grid_number)
        
        endtime = time.time() + self.config.time_out
        df, grid = self.grid_dataframe(grid_number=grid_number)

        tmodal_layer = self.check_layers(term_layer)
        container_id_before = self.get_current_container().get('id')

        while time.time() < endtime and not success and not reached_end:
            if df is None or df.empty:
                reached_end = True
                break
            
            columns_normalized = list(map(lambda x: str(x).strip().lower(), df.columns))
            missing_columns = []
            if first_column:
                cols_to_check = first_column if isinstance(first_column, list) else [first_column]

                for col in cols_to_check:
                    if str(col).strip().lower() not in columns_normalized:
                        missing_columns.append(col)

            if second_column and str(second_column).strip().lower() not in columns_normalized:
                missing_columns.append(second_column)

            if missing_columns:
                column_not_found = ', '.join(missing_columns)
                break

            index_number = self.find_matches_in_df(df, matches_values)

            if index_number:
                for idx in list(index_number):
                    index = int(idx)
                    last_row_index = len(df) - 1

                    element_td, second_td = self.get_row_target_element(grid, index)

                    if not element_td:
                        continue

                    if index == last_row_index:
                        self.set_grid_focus(grid_number)
                        self.click(second_td, click_type=enum.ClickType.SELENIUM)
                        ActionChains(self.driver).key_down(Keys.DOWN).perform()
                        element_td, second_td = self._refresh_element_td(grid_number=grid_number,
                                                                         matches_values=matches_values)
                        if not element_td:
                            continue

                    self.set_grid_focus(grid_number)
                    self.click(second_td, click_type=enum.ClickType.SELENIUM)
                    self.wait_blocker()
                    
                    # For cases that open a help
                    if self.check_layers(term_layer) > tmodal_layer:
                        logger().debug('A new layer has been identified.')
                        success = True
                        break

                    # For cases that close the current container
                    if self.get_current_container().get('id') != container_id_before:
                        logger().debug('The container has been changed.')
                        success = True
                        break
                    
                    clicked_result = self.performing_additional_click(element_td, grid_number=grid_number,
                                                                      matches_values=matches_values)

                    if clicked_result:
                        clicked_any = True

                    if not itens and clicked_result:
                        success = True
                        break

                if success:
                    break

            last_df = df
            df, grid, changed = self.move_to_next_grid_chunk(grid, last_df, grid_number=grid_number)
            if not changed:
                reached_end = True

        if column_not_found:
            self.log_error(f"Column doesn't found on the screen! {column_not_found}")

        if itens:
            success = clicked_any

        if not success:
            self.log_error(f"Content doesn't found on the screen! {first_content}")

    def get_row_divs_style(self, tr_element):
        """
        [Internal]

        Gets the "style" attribute of the inner div of every column (td) inside
        the given row (tr). Columns without an inner div will have None in their
        respective position.

        :param tr_element: The row (tr) Selenium WebElement to extract the columns' divs style from.
        :type tr_element: Selenium object

        :return: A list with the style attribute string of each column's div, in order.
        :rtype: list of str

        Usage:

        >>> # Calling the method:
        >>> tr = self.execute_js_selector('tbody > tr', sel_grid)[0]
        >>> styles = self.get_row_divs_style(tr)
        """
        if tr_element is None:
            return []

        columns = tr_element.find_elements(By.CSS_SELECTOR, 'td')
        styles = []

        for column in columns:
            inner_div = next(iter(column.find_elements(By.CSS_SELECTOR, 'div')), None)
            styles.append(inner_div.get_attribute('style') if inner_div else None)

        return styles

    def get_box_state(self, current_element):
        try:
            inner_div = next(iter(current_element.find_elements(By.CSS_SELECTOR, 'div')), None)
            if inner_div:
                return inner_div.get_attribute('style')
            return current_element.get_attribute('style')
        except Exception:
            return None
                
    def performing_additional_click(self, element_td, grid_number=0, matches_values=None):
        """
        [Internal]

        Retries clicking on a grid element, cycling through click strategies until success.

        :param element_td: Selenium element to click.
        :param grid_number: Index of the grid on screen.
        :type grid_number: int
        :return: True if click is considered successful; otherwise False.
        :rtype: bool
        """
        
        if not element_td:
            return False

        success = False
        click_type = 1
        endtime = time.time() + self.config.time_out

        last_box_state = self.get_box_state(element_td)
        container_id_before = self.get_current_container().get('id')
        logger().debug(f'Before: {last_box_state}')         
        
        while time.time() < endtime and not success:
            term_layer = 'wa-dialog'
            tmodal_layer = self.check_layers(term_layer)

            self.set_grid_focus(grid_number)

            self.performing_click(element_td, click_type)

            time.sleep(2)

            # For cases that open a help
            if self.check_layers(term_layer) > tmodal_layer:
                logger().debug('A new layer has been identified.')
                return True

            # For cases that close the current container
            if self.get_current_container().get('id') != container_id_before:
                logger().debug('The container has been changed.')
                return True

            if matches_values:
                element_td, _ = self._refresh_element_td(grid_number=grid_number,
                                                        matches_values=matches_values)
            
            if not element_td:
                break

            new_box_state = self.get_box_state(element_td)

            logger().debug(f'After: {new_box_state}')

            if last_box_state is not None and new_box_state is not None:
                success = (last_box_state != new_box_state)

            click_type +=  1
            if click_type > 4:
                click_type = 1

        return success

    def set_grid_focus(self, grid_number=0):
        """
        [Internal]
        """
        count = 0
        click_type = 2
        df, grid = self.grid_dataframe(grid_number=grid_number)
        sel_grid  = self.soup_to_selenium(grid)
        success = lambda: 'focus' in sel_grid.get_attribute('class')

        while count < 4 and not success():
            self.wait_blocker()
            self.click(sel_grid, click_type=enum.ClickType(click_type))  
            count += 1

            if count == 3:
                click_type = 3

    def grid_dataframe(self, grid_number=0, wait=True, check_error=True, current_container=False, throw_error=True):
        """
        [Internal]
        """
        term = self.grid_selectors["new_web_app"]

        if wait:
            self.wait_element_timeout(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR)

        grid = self.get_grid(grid_number=grid_number, wait=wait, check_error=check_error,
                            current_container=current_container)

        if not grid:
            if throw_error:
                self.log_error("Couldn't find grid")
            else:
                return (pd.DataFrame(), None)

        try:
            shadow_grid = self.soup_to_selenium(grid)
            shadow_table = next(iter(self.execute_js_selector('table', shadow_grid)), None)

            if not shadow_table:
                return (pd.DataFrame(), grid)

            shadow_html = shadow_table.get_attribute('outerHTML')
            df_raw = next(iter(pd.read_html(StringIO(shadow_html))), pd.DataFrame())

            if df_raw is None or df_raw.empty:
                return (pd.DataFrame(), grid)

            converters = {c: lambda x: str(x) for c in df_raw.columns}
            df = next(iter(pd.read_html(StringIO(shadow_html), converters=converters)), pd.DataFrame())

            if df is None:
                df = pd.DataFrame()

            if not df.empty:
                df = df.fillna('Not Value')

            return (df, grid)
        except Exception:
            return (pd.DataFrame(), grid)

    def wait_element_is_blocked(self, parent_id):
        """
        [Internal]

        Waits for a panel element to become blocked (readonly or hidden).

        :param parent_id: The ID attribute of the parent panel element to check.
        :type parent_id: str

        :return: True if the element is blocked (readonly or hidden), False otherwise.
        :rtype: bool
        """

        logger().debug("Wait for element to be blocked...")

        element = False

        endtime = time.time() + 10

        while(time.time() < endtime and not element):

            tpanels = self.get_current_container().select(".tpanel")

            if tpanels:

                tpanels_filtered = list(filter(lambda x: self.element_is_displayed(x), tpanels))

                element = next(iter(list(filter(lambda x: x.attrs["id"] == parent_id, tpanels_filtered))), None)

        if element:
            return  "readonly" in element.get_attribute_list("class") or "hidden"  in element.get_attribute_list("class")
        else:
            return False

    def ScrollGrid(self, column, match_value, grid_number=1):
        """
        Scrolls Grid until a matching column is found.

        :param column: The column to be matched.
        :type column: str
        :param match_value: The value to be matched in defined column.
        :type match_value: str
        :param grid_number: Which grid should be used when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int

        Usage:

        >>> # Calling the method to scroll to a column match:
        >>> oHelper.ScrollGrid(column="Branch",match_value="D MG 01 ")
        >>> #--------------------------------------------------
        >>> # Calling the method to scroll to a column match of the second grid:
        >>> oHelper.ScrollGrid(column="Branch", match_value="D MG 01 ", grid_number=2)
        """
        grid_number -= 1
        td_element = None
        actions = ActionChains(self.driver)

        self.wait_element_timeout(term = column, scrap_type = enum.ScrapType.TEXT, timeout = self.config.time_out , optional_term = 'label')
        endtime = time.time() + self.config.time_out

        grid = self.get_grid(grid_number)
        if self.webapp_shadowroot():
            rows = self.driver.execute_script("return arguments[0].shadowRoot.querySelectorAll('tbody tr')", self.soup_to_selenium(grid))
            get_current = self.get_selected_row(rows)
            column_enumeration = self.driver.execute_script("return arguments[0].shadowRoot.querySelectorAll('thead th')", self.soup_to_selenium(grid))
            chosen_column = next(iter(list(filter(lambda x: column.lower() in x.text.lower(), column_enumeration))), None)
            column_index = chosen_column.get_attribute('id') if chosen_column else self.log_error("Couldn't find chosen column.")
            current_td = f'td[id="{column_index}"]'

            current = get_current
            td = self.driver.execute_script(f"return arguments[0].shadowRoot.querySelectorAll('{current_td}')",self.soup_to_selenium(grid))
        else:
            get_current = lambda: self.selected_row(grid_number)
            column_enumeration = list(enumerate(grid.select("thead label")))
            chosen_column = next(iter(list(filter(lambda x: column in x[1].text, column_enumeration))), None)
            column_index = chosen_column[0] if chosen_column else self.log_error("Couldn't find chosen column.")

            current = get_current()
            td = lambda: next(iter(current.select(f"td[id='{column_index}']")), None)

            frozen_table = next(iter(grid.select('table.frozen-table')),None)
            if (not self.click_grid_td(td()) and not frozen_table):
                self.log_error(" Couldn't click on column, td class or tr is not selected ")

        while( time.time() < endtime and  not td_element ):

            grid = self.get_grid(grid_number)
            if self.webapp_shadowroot():
                current = get_current
                td_list = self.driver.execute_script(f"return arguments[0].shadowRoot.querySelectorAll('{current_td}')",self.soup_to_selenium(grid))
            else:
                current = get_current()
                td_list = grid.select(f"td[id='{column_index}']")

            td_element_not_filtered = next(iter(td_list), None)
            td_list_filtered  = list(filter(lambda x: x.text.strip() == match_value and self.element_is_displayed(x) ,td_list))
            td_element = next(iter(td_list_filtered), None)

            if self.webapp_shadowroot():
                if not td_element:
                    td_element_not_filtered.click()
                    actions.key_down(Keys.PAGE_DOWN).perform()

            else:
                if not td_element and next(self.scroll_grid_check_elements_change(xpath_soup(td_element_not_filtered))):
                    actions.key_down(Keys.PAGE_DOWN).perform()
                    self.wait_element_is_not_displayed(td().parent)

        if not td_element:
            self.log_error("Scroll Grid couldn't find the element")
        else:
            td_element.click()

        if not self.webapp_shadowroot() and frozen_table:
            self.soup_to_selenium(td_element.next_sibling).click()

            self.click(self.soup_to_selenium(td_element))

    def click_grid_td(self, td_soup):
        """
         Click on a td element and checks if is selected

        :param td: The column to be matched.
        :type td: bs4 element

        >>> # Calling the method to click on td and check if is selected:
        >>> oHelper.click_grid_td(td)
        """
        success = None
        endtime = time.time() + 10

        while ( not success and time.time() < endtime ):
            try:
                td_selenium = lambda: self.soup_to_selenium(td_soup)
                tr_selenium_class = lambda: self.soup_to_selenium(td_soup.parent).get_attribute('class')
                td_is_selected = lambda: True if 'selected' in td_selenium().get_attribute('class') or 'selected' in tr_selenium_class() else False
                self.set_element_focus(td_selenium())
                td_selenium().click()
                if not td_is_selected():
                    self.wait_until_to( expected_condition = "visibility_of", element = td_selenium, timeout=True)
                    self.wait_until_to(expected_condition="element_to_be_clickable", element = td_selenium, locator = By.XPATH, timeout=True)

                    success = td_is_selected()
                else:
                    success = td_is_selected()
            except:
                pass
        return success

    def scroll_grid_check_elements_change(self, xpath):
        """
        [Internal]
        Used to check PG_DOWN correct execute.

        """
        elements_set = set()
        elements_set.add(xpath)
        yield True if xpath else False
        while(True):
            old_lenght = len(elements_set)
            elements_set.add(xpath)
            yield True if len(elements_set) > old_lenght and xpath  else False


    def selected_row(self, grid_number = 0):
        """
        [Internal]

        Returns the selected row in the grid.

        :param grid_number: Which grid should be used when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int

        Usage:

        >>> # Calling the method to return the selected row:
        >>> oHelper.selected_row(grid_number = 0)

        """
        row_selected = None
        grid = self.get_grid(grid_number)
        if grid:
            row = next(iter(grid.select('tbody tr.selected-row')), None)
            column = next(iter(grid.select('td.selected-cell')), None)
            row_selected = column.parent  if column else row

        return row_selected

    def wait_selected_row(self, grid_number = 0, column_index = 0, text = "default-text", time_out = 5):
        """
        [Internal]

        This method expects the selected line to be the line with the text value entered.

        :param grid_number: Which grid should be used when there are multiple grids on the same screen. - **Default:** 0
        :type grid_number: int
        :param column_index: The column index
        :type column_index: int
        :param text: The value of column to be matched
        :type text: string

        Usage:

        >>> # Calling the method to wait the selected row:
        >>> oHelper.wait_selected_row(grid_number = 0, column_index = 0, text= "value" )
        """
        success = False
        endtime = time.time() + time_out
        while( time.time() < endtime and not success):
            current = self.selected_row(grid_number)
            td = next(iter(current.select(f"td[id='{column_index}']")), None)
            success = td.text in text

    def get_grid(self, grid_number=0, grid_element = None, grid_list=False, wait=True, check_error=True, current_container=False):
        """
        [Internal]
        Gets a grid BeautifulSoup object from the screen.

        If the grid is not found within the configured time_out, this method performs one
        additional attempt with `filter_blocked_containers` disabled, to handle cases where
        a container is intermittently stuck in a "blocked" state and would otherwise never
        be matched. The flag is always restored to True before returning.

        :param grid_number: The number of the grid on the screen.
        :type grid_number: int
        :param grid_element: Grid class name in HTML ex: ".tgrid".
        :type grid_element: str
        :param grid_list: Return all grids.
        :type grid_list: bool
        :param wait: If False, doesn't wait/loop for the grid to appear, just checks once and returns whatever grids are found immediately.
        :type wait: bool
        :param check_error: If True, checks for error/warning screens while searching for the grid.
        :type check_error: bool
        :param current_container: If False, the grid is queried via web_scrap. If True, it is selected directly from the current container.
        :type current_container: bool

        :return: Grid BeautifulSoup object
        :rtype: BeautifulSoup object

        Usage:

        >>> # Calling the method:
        >>> my_grid = self.get_grid()
        >>> # Calling without waiting for the grid:
        >>> my_grid = self.get_grid(wait=False)
        """
        success = None
        grids = None
        term = self.grid_selectors["new_web_app"]
        try_containers_blocked = False

        endtime = time.time() + self.config.time_out
        while(not success):

            if try_containers_blocked:
                logger().debug("Looking for element without blocked-container filtering.")

            if not current_container:
                grids = self.web_scrap(term= grid_element or term, scrap_type=enum.ScrapType.CSS_SELECTOR,
                                       check_error=check_error)
            else:
                container = self.get_current_container()
                if container:
                    grids = container.select(grid_element or term)
            
            if grids:
                grids = self.filter_active_tabs(grids)
                grids = list(filter(lambda x: self.element_is_displayed(x), grids))
                if grids:
                    if grid_list:
                        success = grids
                    elif len(grids) - 1 >= grid_number:
                        success = grids[grid_number]

            if not wait:
                break

            if time.time() > endtime and not try_containers_blocked:
                self.filter_blocked_containers = False
                try_containers_blocked = True
            
            elif time.time() > endtime and try_containers_blocked:
                break

        if success and try_containers_blocked:
            logger().debug("Element found without blocked-container filtering.")

        self.filter_blocked_containers = True

        if success:
            return success
        elif not wait:
            return grids
        else:
            self.log_error("Couldn't find grid.")

    def check_mask(self, element):
        """
        [Internal]

        Checks whether the element has a mask or not.

        :param element: The element that must be checked.
        :type element: Selenium object

        :return: Boolean if element has a mask or not.
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> self.check_mask(my_element)
        """
        reg = (r"^[1-9.\/-:\+]+|(@. )[1-9.\/-:\+]+")
        mask = element.get_attribute("picture")
        if mask is None:
            child = element.find_elements(By.CSS_SELECTOR, "input")
            if child:
                mask = child[0].get_attribute("picture")

        return (mask != "" and mask is not None and (re.findall(reg, mask)))

    def remove_mask(self, string, valtype=None, element=None):
        """
        [Internal]

        Removes special characters from received string.

        :param string: The string that would have its characters removed.
        :type string: str

        :return: The string with its special characters removed.
        :rtype: str

        Usage:

        >>> # Calling the method:
        >>> value_without_mask = self.remove_mask("111-111.111")
        >>> # value_without_mask == "111111111"
        """
        if type(string) is str:
            if valtype == 'N':
                if element:
                    pattern = (r'\,')
                    if re.findall(pattern, element.get_attribute('picture')):
                        return self.remove_numeric_mask(string)
            else:
                return self.remove_non_numeric_mask(string)
        return string

    def remove_numeric_mask(self, string):
        return string.replace('.', '')

    def remove_non_numeric_mask(self, string):
                caracter = (r'[.\/+-]')
                if string[0:4] != 'http':
                    match = re.findall(caracter, string)
                    if match:
                        string = re.sub(caracter, '', string)
                return string

    def SetKey(self, key, grid=False, grid_number=1, additional_key="", wait_show = "", step = 3, wait_change=False):
        """
        Press the desired key on the keyboard on the focused element.

        .. warning::
            If this methods is the first to be called, we strongly recommend using some wait methods like WaitShow().

        .. warning::
            Before using this method, set focus on any element.

        Supported keys: F1 to F12, CTRL+Key, ALT+Key, Up, Down, Left, Right, ESC, Enter and Delete ...

        :param key: Key that would be pressed
        :type key: str
        :param grid: Boolean if action must be applied on a grid. (Usually with DOWN key)
        :type grid: bool
        :param grid_number: Grid number of which grid should be used when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int
		:param additional_key: Key additional that would be pressed.
        :type additional_key: str
        :param wait_show: String that will hold the wait after press a key.
        :type wait_show: str
        :param step: The amount of time each step should wait. - **Default:** 3
        :type step: float
        :param wait_change: Bool when False it skips the wait for html changes.
        :type wait_change: Bool

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetKey("ENTER")
        >>> #--------------------------------------
        >>> # Calling the method on a grid:
        >>> oHelper.SetKey("DOWN", grid=True)
        >>> #--------------------------------------
        >>> # Calling the method on the second grid on the screen:
        >>> oHelper.SetKey("DOWN", grid=True, grid_number=2)
        >>> #--------------------------------------
        >>> # Call the method with WaitShow when you expect a new window or text to appear on the screen:
        >>> oHelper.SetKey( key = "F12", wait_show="Parametros", step = 3 )
        >>> #--------------------------------------
        >>> # Calling the method with special keys (using parameter additional_key):
        >>> oHelper.SetKey(key="CTRL", additional_key="A")
        """
        self.wait_blocker()
        logger().info(f"Key pressed: {key + '+' + additional_key if additional_key != '' else key }")

        #JavaScript function to return focused element if DIV/Input OR empty if other element is focused

        script = """
        var getActiveElement = () => {
	        if(document.activeElement.tagName.toLowerCase() == "input" || document.activeElement.tagName.toLowerCase() == "div"){
		        if(document.activeElement.attributes["id"]){
			        return document.activeElement.attributes["id"].value
		        }else if(document.activeElement.parentElement.attributes["id"]){
			        return document.activeElement.parentElement.attributes["id"].value
		        }
            }
	        return ""
        }

        return getActiveElement()
        """
        key = key.upper()
        endtime = time.time() + self.config.time_out
        hotkey = ["CTRL","ALT","SHIFT"]
        grid_number-=1
        tries = 0
        success = False

        try:
            if key in hotkey and not additional_key:
                self.log_error("Additional key is empty")

            if key == "DOWN" and grid:
                grid_number = 0 if grid_number is None else grid_number
                self.grid_input.append(["", "", grid_number, True])
                return

            while(time.time() < endtime and not success):
                logger().debug(f"Trying press key")
                if key not in hotkey and self.supported_keys(key):
                    if grid:
                        if key != "DOWN":
                            self.LoadGrid()
                        grids = self.get_grid(grid_list=True)
                        if grids and key == "DELETE":
                            rows = list(map(lambda x: self.driver.execute_script(
                                "return arguments[0].shadowRoot.querySelectorAll('tbody tr')",
                                self.soup_to_selenium(x)), grids))
                            rows = self.flatten_list(rows)
                            rows_before = list(map(lambda x: x.get_attribute('style'), rows))
                        success = self.send_action(action=ActionChains(self.driver).key_down(self.supported_keys(key)).perform, wait_change=wait_change)
                        if key == "DELETE" and grids and rows_before:
                            rows_after = list(map(lambda x: x.get_attribute('style'), rows))
                            if rows_after == rows_before:
                                self.send_action(
                                    action=ActionChains(self.driver).key_down(self.supported_keys(key)).perform,
                                    wait_change=False)
                    elif tries > 0:
                        ActionChains(self.driver).key_down(self.supported_keys(key)).perform()
                        tries = 0
                    else:
                        time.sleep(2)
                        Id = self.driver.execute_script(script)
                        if Id:
                            element = lambda: self.driver.find_element(By.ID, Id)
                            self.set_element_focus(element())
                            success = self.send_action(ActionChains(self.driver).move_to_element(element()).send_keys(
                                self.supported_keys(key)).perform, wait_change=wait_change)
                            tries += 1
                        else:
                            success = self.send_action(action=ActionChains(self.driver).send_keys(self.supported_keys(key)).perform, wait_change=wait_change)

                elif additional_key:
                    success = self.send_action(action=ActionChains(self.driver).key_down(self.supported_keys(key)).send_keys(additional_key.lower()).key_up(self.supported_keys(key)).perform, wait_change=wait_change)

                if wait_show:
                    success = self.WaitShow(wait_show, timeout=step, throw_error = False)


        except WebDriverException as e:
            self.log_error(f"SetKey - Screen is not load: {e}")
        except Exception as error:
            logger().exception(str(error))

    def flatten_list(self, matrix):
        flattened_list = []
        for element in matrix:
            if isinstance(element, list):
                flattened_list.extend(self.flatten_list(element))
            else:
                flattened_list.append(element)
        return flattened_list

    def supported_keys(self, key = ""):
        """
        [Internal]
        """
        try:
            supported_keys = {
                "F1" : Keys.F1,
                "F2" : Keys.F2,
                "F3" : Keys.F3,
                "F4" : Keys.F4,
                "F5" : Keys.F5,
                "F6" : Keys.F6,
                "F7" : Keys.F7,
                "F8" : Keys.F8,
                "F9" : Keys.F9,
                "F10" : Keys.F10,
                "F11" : Keys.F11,
                "F12" : Keys.F12,
                "UP" : Keys.UP,
                "DOWN" : Keys.DOWN,
                "LEFT" : Keys.LEFT,
                "RIGHT" : Keys.RIGHT,
                "DELETE" : Keys.DELETE,
                "ENTER" : Keys.ENTER,
                "ESC" : Keys.ESCAPE,
                "CTRL" : Keys.CONTROL,
                "ALT" : Keys.ALT,
                "NUMPAD0" : Keys.NUMPAD0,
                "NUMPAD1" : Keys.NUMPAD1,
                "NUMPAD2" : Keys.NUMPAD2,
                "NUMPAD3" : Keys.NUMPAD3,
                "NUMPAD4" : Keys.NUMPAD4,
                "NUMPAD5" : Keys.NUMPAD5,
                "NUMPAD6" : Keys.NUMPAD6,
                "NUMPAD7" : Keys.NUMPAD7,
                "NUMPAD8" : Keys.NUMPAD8,
                "NUMPAD9" : Keys.NUMPAD9,
                "MULTIPLY" : Keys.MULTIPLY,
                "ADD" : Keys.ADD,
                "SEPARATOR" : Keys.SEPARATOR,
                "SUBTRACT" : Keys.SUBTRACT,
                "DECIMAL" : Keys.DECIMAL,
                "DIVIDE" : Keys.DIVIDE,
                "META" : Keys.META,
                "COMMAND" : Keys.COMMAND,
                "NULL" : Keys.NULL,
                "CANCEL" : Keys.CANCEL,
                "HELP" : Keys.HELP,
                "BACKSPACE" : Keys.BACKSPACE,
                "TAB" : Keys.TAB,
                "CLEAR" : Keys.CLEAR,
                "RETURN" : Keys.RETURN,
                "SHIFT" : Keys.SHIFT,
                "PAUSE" : Keys.PAUSE,
                "ESCAPE" : Keys.ESCAPE,
                "SPACE" : Keys.SPACE,
                "END" : Keys.END,
                "HOME" : Keys.HOME,
                "INSERT" : Keys.INSERT,
                "SEMICOLON" : Keys.SEMICOLON,
                "EQUALS" : Keys.EQUALS,
                "ARROW_LEFT" : Keys.ARROW_LEFT,
                "ARROW_UP" : Keys.ARROW_UP,
                "ARROW_RIGHT" : Keys.ARROW_RIGHT,
                "ARROW_DOWN" : Keys.ARROW_DOWN,
                "BACK_SPACE" : Keys.BACK_SPACE,
                "LEFT_SHIFT" : Keys.LEFT_SHIFT,
                "LEFT_CONTROL" : Keys.LEFT_CONTROL,
                "LEFT_ALT" : Keys.LEFT_ALT,
                "PAGE_UP" : Keys.PAGE_UP ,
                "PAGE_DOWN" : Keys.PAGE_DOWN

            }

            return supported_keys[key.upper()]

        except KeyError:
            self.log_error("Key is not supported")

    def SetFocus(self, field, grid_cell, row_number, position):
        """
        Sets the current focus on the desired field.

        :param field: The field that must receive the focus.
        :type field: str
        :param grid_cell: Indicates if the element that deserve focus is on a grid.
        :type grid_cell: bool
        :param row_number: Number of row in case of multiples rows.
        :type row_number: int
        :param position: Position which element is located. - **Default:** 1
        :type position: int

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetFocus("A1_COD")
        >>> oHelper.SetFocus("A1_COD", grid_cell = True)
        """

        logger().debug(f"Setting focus on element {field}.")

        if grid_cell:
            if self.webapp_shadowroot():
                self.wait_element(term=field, scrap_type=enum.ScrapType.MIXED,
                                  optional_term='.dict-tgetdados, .dict-tcbrowse, .dict-msbrgetdbase,.dict-tgrid,.dict-brgetddb',
                                  main_container="body")
            else:
                self.wait_element(field)

            self.ClickGridCell(field, row_number)
            time.sleep(1)
            ActionChains(self.driver).key_down(Keys.ENTER).perform()
            time.sleep(1)
        else:

            label = False if re.match(r"\w+(_)", field) else True

            if label:
                container = self.get_current_container()
                labels = container.select('label')

                label_text_filtered = re.sub(r"[:;*?]", "", field)
                label_filtered = next(iter(list(filter(
                    lambda x: re.sub(r"[:;*?]", "", x.text) == label_text_filtered, labels))), None)

                if label_filtered and not self.element_is_displayed(label_filtered):
                    self.scroll_to_element(self.soup_to_selenium(label_filtered))

            element = ''
            endtime = time.time() + self.config.time_out
            while time.time() < endtime and not element:
                element = self.web_scrap(field, scrap_type=enum.ScrapType.TEXT, optional_term="label",
                                         main_container=self.containers_selectors["Containers"], label=label,
                                         position=position)
                if isinstance(element, list):
                    element = next(iter(element), None)

                if not element:
                    element = next(iter(self.web_scrap(f"[name$='{field}']", scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                       main_container=self.containers_selectors["Containers"],
                                                       label=label, position=position)), None)
            if element:
                if self.webapp_shadowroot():
                    element = self.soup_to_selenium(element)
                    input_element = next(iter(self.execute_js_selector('input', element)), None)
                    if input_element:
                        element = input_element

                element = element if self.webapp_shadowroot() else self.soup_to_selenium(element)

                if element and not self.element_is_displayed(element):
                    self.scroll_to_element(element)
            try:
                self.set_element_focus(element)
                active_element = self.switch_to_active_element()
                input_active_element = next(iter(self.execute_js_selector('input', self.switch_to_active_element())), None)
                if active_element != element and input_active_element != element:
                    self.click(element, click_type=enum.ClickType.SELENIUM)
            except Exception as e:
                logger().exception(f"Warning: SetFocus: '{field}' - Exception {str(e)}")

    def click_check_radio_button(self, field, value, name_attr = False, position = 1, direction=None):
        """
        [Internal]
        Identify and click on check or radio button.

        :param field: The field that would receive the input.
        :type field: str
        :param value: The value that must be on the checkbox or grid.
        :type value: bool

        :return: The element that changed value.
        :rtype: Selenium object

        Usage:

        >>> # Calling the method:
        >>> element = self.check_checkbox("CheckBox1", True)
        """
        logger().info(f'Clicking in "{self.returns_printable_string(field)}"')

        position -= 1
        field = field.strip()
        element_list = []

        endtime = time.time() + self.config.time_out
        while(time.time() < endtime and not element_list):
            if re.match(r"\w+(_)", field):
                self.wait_element(term=f"[name$='{field}']", scrap_type=enum.ScrapType.CSS_SELECTOR)
                element_list = self.web_scrap(term=f"[name$='{field}']", scrap_type=enum.ScrapType.CSS_SELECTOR, position=position)
            else:
                if self.webapp_shadowroot():
                    self.wait_element(field, scrap_type=enum.ScrapType.MIXED, second_term='label', optional_term="wa-radio, wa-checkbox")
                    element_list = self.web_scrap(term=field, scrap_type=enum.ScrapType.MIXED, second_term='label', optional_term="wa-radio, wa-checkbox", position=position)
                else:
                    self.wait_element(field, scrap_type=enum.ScrapType.MIXED, optional_term="label")
                    element_list = self.web_scrap(term=field, scrap_type=enum.ScrapType.MIXED, optional_term=".tradiobutton .tradiobuttonitem label, .tcheckbox input", position=position)


        if not element_list:
            self.log_error(f"Couldn't find {field} radio element")

        if element_list and len(element_list) -1 >= position:
            element = element_list[position]

        if self.webapp_shadowroot():
            if isinstance(element, list):
                element = next(iter(element), None)

            if re.match(r"\w+(_)", field) and element.name == 'wa-text-input':
                container = self.get_current_container()
                active_tab = self.filter_active_tabs(container)

                box_elements = self.web_scrap(term="wa-radio, wa-checkbox", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")
                box_elements = list(filter(lambda x: self.element_is_displayed(x), box_elements))

                container_size = self.get_element_size(container['id'])

                # The safe values add to postion of element
                width_safe, height_safe = self.width_height(container_size)
                label_s = lambda: self.soup_to_selenium(element)
                if self.webapp_shadowroot():
                    xy_label = label_s().location
                else:
                    xy_label = self.driver.execute_script('return arguments[0].getPosition()', label_s())

                position_list = list(map(lambda x:(x[0], self.get_position_from_bs_element(x[1])), enumerate(box_elements)))
                position_list = self.filter_by_direction(xy_label, width_safe, height_safe, position_list, direction)
                distance      = self.get_distance_by_direction(xy_label, position_list, direction)
                if distance:
                    elem = min(distance, key = lambda x: abs(x[1]))
                    element = box_elements[elem[0]]

                    element = self.soup_to_selenium(element)
                    elem_value = lambda: element.get_attribute('checked')
                    chck = lambda: False if not elem_value() else True
                    while time.time() < endtime and chck() != value:
                        self.send_action(action=self.click, element=lambda: element)
            elif element:
                self.scroll_to_element(element)

                self.double_click(element)
        else:
            if 'input' not in element and element:
                input_element = next(iter(element.find_parent().select("input")), None)

            if not input_element:
                self.log_error(f"Couldn't find {field} input element")

            xpath_input = lambda: self.driver.find_element(By.XPATH, xpath_soup(input_element))

            self.scroll_to_element(xpath_input())

            self.click(xpath_input())

    def result_checkbox(self, field, value):
        """
        [Internal]

        Checks expected value of a Checkbox element.

        :param field: The field whose value would be checked.
        :type field: str
        :param value: The expected value of the radio button.
        :type value: bool

        :return: Boolean if expected value was found on the element or not.
        :rtype: bool

        Usage:

        >>> # Calling the method:
        >>> assertion_value = self.result_checkbox("CheckBox1", True)
        """
        result = False
        time.sleep(1)
        lista = self.driver.find_elements(By.CSS_SELECTOR, ".tcheckbox.twidget")
        for line in lista:
            if line.is_displayed() and line.get_attribute('name').split('->')[1] == field:
                if "CHECKED" in line.get_attribute('class').upper():
                    result = True
        return result

    def clear_grid(self):
        """
        [Internal]

        Empties the global grid list variables.

        Usage:

        >>> # Calling the method:
        >>> self.clear_grid()
        """
        self.grid_input = []
        self.grid_check = []

    def input_grid_appender(self, column, value, grid_number=0, new=False, row=None, check_value = True, duplicate_fields=[], position=0, ignore_case=True, grid_memo_field=False):
        """
        [Internal]

        Adds a value to the input queue of a grid.

        :param column: The column of the grid that would receive the input.
        :type column: str
        :param value: The value that would be inputted.
        :type value: str
        :param grid_number: Which grid should be used when there are multiple grids on the same screen. - **Default:** 0
        :type grid_number: int
        :param new: Boolean value if this is a new line that should be added. - **Default:** 1
        :type new: bool
        :param row: Row number that will be filled
        :type row: int

        Usage:

        >>> # Calling the method:
        >>> self.input_grid_appender("A1_COD", "000001", 0)
        >>> # ---------------------------------------------
        >>> # Calling the method for a new line:
        >>> self.input_grid_appender("", "", 0, True)
        """
        if row is not None:
            row -= 1

        self.grid_input.append([column, value, grid_number, new, row, check_value, duplicate_fields, position, ignore_case, grid_memo_field])

    def check_grid_appender(self, line, column, value=None, grid_number=0, position=1, ignore_case=True):
        """
        [Internal]

        Adds a value to the check queue of a grid.

        :param line: The line of the grid that would be checked.
        :type line: int
        :param column: The column of the grid that would be checked.
        :type column: str
        :param value: The value that is expected.
        :type value: str
        :param grid_number: Which grid should be used when there are multiple grids on the same screen. - **Default:** 0
        :type grid_number: int

        Usage:

        >>> # Calling the method:
        >>> self.check_grid_appender(0,"A1_COD", "000001", 0)
        """
        self.grid_check.append([line, column, value, grid_number, position, ignore_case])

    def LoadGrid(self):
        """
        This method is responsible for running all actions of the input and check queues
        of a grid. After running, the queues would be empty.

        Must be called after SetValue and CheckResult calls that has the grid parameter set to True.

        Usage:

        >>> # After SetValue:
        >>> oHelper.SetValue("A1_COD", "000001", grid=True)
        >>> oHelper.LoadGrid()
        >>> #--------------------------------------
        >>> # After CheckResult:
        >>> oHelper.CheckResult("A1_COD", "000001", grid=True, line=1)
        >>> oHelper.LoadGrid()
        """

        x3_dictionaries = self.create_x3_tuple()
        selector = ".dict-tgetdados, .dict-tgrid, .dict-tcbrowse, .dict-msbrgetdbase,.dict-brgetddb, .dict-twbrowse"

        for field in self.grid_input:
            self.wait_element(term=selector, scrap_type=enum.ScrapType.CSS_SELECTOR)
            # if new line parameter and field column is empty
            if field[3] and field[0] == "":
                self.new_grid_line(field)
            else:
                self.wait_blocker()
                logger().info(f"Filling grid field: {field[0]}")
                self.fill_grid(field, x3_dictionaries)

        for field in self.grid_check:
            logger().info(f"Checking grid field value: {field[1]}")
            self.check_grid(field, x3_dictionaries, position=field[4])

        self.clear_grid()

    def create_x3_tuple(self):
        """
        [Internal]

        Returns a tuple of dictionaries of field information based on all fields in the grid queues.

        :return: A tuple containing the needed x3 information.
        :rtype: Tuple of Dictionaries

        Usage:

        >>> # Calling the method:
        >>> x3_dictionaries = self.create_x3_tuple()
        """
        x3_dictionaries = ()
        inputs = list(map(lambda x: x[0], self.grid_input))
        checks = list(map(lambda x: x[1], self.grid_check))
        fields = list(filter(lambda x: "_" in x, inputs + checks))
        if fields:
            x3_dictionaries = self.get_x3_dictionaries(fields)
        return x3_dictionaries

    @count_time
    def fill_grid(self, field, x3_dictionaries):
        """
        [Internal]

        Fills a grid field with a new value.

        :param field: The field that must be filled.

        :type field: list
        :param x3_dictionaries: A tuple containing dictionaries of field information.
        :type x3_dictionaries: Tuple of dictionaries
        :type x3_dictionaries: Tuple of Dictionaries

        """

        if isinstance(field[1], str) and field[1].strip() == "":
            logger().debug(f"Skipping fill_grid for field '{field[0]}' - empty string value provided")
            return

        field_to_label, field_to_valtype = self.extract_field_info(x3_dictionaries)
        field_one = self.get_field_one(field)
        layer_selector = self.get_layer_selector(field)

        self.fill_grid_loop(field, field_to_label, field_to_valtype, field_one, layer_selector)

    def extract_field_info(self, x3_dictionaries):
        field_to_label = {}
        field_to_valtype = {}
        if x3_dictionaries:
            field_to_label = x3_dictionaries[2]
            field_to_valtype = x3_dictionaries[0]
        return field_to_label, field_to_valtype

    def get_field_one(self, field):
        if field[1] == True:
            return 'is a boolean value'
        elif field[1] == False:
            return ''
        elif isinstance(field[1], str):
            return self.remove_mask(field[1]).strip()
        return ""

    def get_layer_selector(self, field):
        return "wa-multi-get" if field[9] else "wa-dialog"


    def fill_grid_loop(self, field, field_to_label, field_to_valtype, field_one, layer_selector):
        """
        [Internal]

        Loops through the grid fields and fills them with the desired values.

        :param field: The field that must be filled.
        :type field: list
        :param field_to_label: A dictionary containing the field labels.
        :type field_to_label: dict
        :param field_to_valtype: A dictionary containing the field valtypes.
        :type field_to_valtype: dict
        :param field_one: The first field of the grid.
        :type field_one: str
        :param user_value: The value that must be filled.
        :type user_value: str
        :param layer_selector: The selector of the layer.
        :type layer_selector: str
        :param check_value: Boolean if the value must be checked.
        :type check_value: bool

        """
        column = field[0]
        value_type = field_to_valtype[field[0]] if '_' in field[0] else None
        user_value = field[1]
        grid_number = field[2]
        row = field[4]
        check_value = field[5]
        duplicate_fields = field[6]
        column_position = field[7]

        cell_filled = False
        selenium_column = None
        checkbox_grid = None
        current_layers = lambda : self.check_layers(layer_selector)
        initial_layers = current_layers()

        endtime = time.time() + self.config.time_out
        while not cell_filled and time.time() < endtime:

            if not selenium_column:
                selenium_column, _ = self.get_grid_cell(column=column, grid_number=grid_number, row=row, field_to_label=field_to_label, position=column_position, duplicate_fields=duplicate_fields)
                current_container = self.get_current_container()
                current_container_id = current_container.get("id")
                checkbox_grid = self._return_checkbox_grid(selenium_column)

            if selenium_column:
                # Handle checkbox input elements when the value is a boolean
                if isinstance(user_value, bool) and checkbox_grid:
                    click_success = self.performing_additional_click(checkbox_grid, grid_number)
                    cell_filled = click_success if check_value else True

                else:
                    cell_opened = self.open_cell(field, initial_layers, element=selenium_column)
                    selenium_input = lambda: self.get_grid_input_element()

                    if selenium_input():
                        if isinstance(selenium_input(), Select):
                            cell_filled = self.select_combo(selenium_input(), user_value)
                            time.sleep(1)
                            # if modal opened close it
                            if current_layers() == initial_layers + 1:
                                self.send_keys(selenium_column, Keys.TAB)
                        else:
                            if cell_opened:
                                self.process_input_element(field, selenium_input, user_value, value_type, initial_layers)
                                self.wait_element_fill(selenium_column, field_one, value_type, timeout=10)

                            # if modal/dialog still opened, skip check value
                            if self.element_exists(term="wa-dialog", scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                position=initial_layers + 1, main_container="body", check_error=False):
                                logger().info(
                                    "Dialog open, skipping value check, Check cell fill")
                                return

                            if check_value:
                                cell_filled = self.compare_cell_value(selenium_column, field_one, value_type)
                                if not cell_filled:
                                    self.search_for_errors()
                            else:
                                cell_filled = True
    
    def _return_checkbox_grid(self, element: WebElement) -> WebElement | None:
        """
        [Internal]

        Finds and returns a checkbox element within a grid cell if present.

        Searches for checkbox elements using CSS selectors that match checkbox icon styles
        in the grid cell. Returns the first checkbox element found or None if no checkbox exists.

        :param element: Selenium element (grid cell) to search for a checkbox element.
        :type element: WebElement
        :return: The first checkbox element found, or None if no checkbox element exists.
        :rtype: WebElement or None
        """

        try:
            term = "div[style*='wfunchk_mdi.png'], div[style*='wfchk_mdi.png']"
            checkbox_div = element.find_elements(By.CSS_SELECTOR, term)

            return next(iter(checkbox_div), None)
        except:
            return None
    
    def compare_cell_value(self, selenium_column, user_value, value_type=None):
        """Compares two values, ignoring formatting differences.

        [Internal]
        :param selenium_column: Selenium object of the grid cell.
        :param user_value: value to be compared.
        :param value_type: field value type attribute (N, C)
        :return:
        """

        match_field = False

        if selenium_column:
            current_cell_value = selenium_column.text.strip()

            match_field = self.check_value_type(current_cell_value, value_type).strip() == user_value.strip()

            if not match_field:
                match_field = self.compare_numeric_values(current_cell_value, user_value)

            return match_field

    @count_time
    def wait_element_fill(self, element, expected_value, value_type, timeout=None):
        """

        :param element: selenium element to get the value
        :param timeout:
        :return:
        """
        endtime = time.time() + (timeout if timeout else self.config.time_out)
        text_is_correct = None
        while time.time() < endtime and not text_is_correct:
            try:
                text_is_correct = self.compare_cell_value(element, expected_value, value_type)
            except:
                pass
        logger().debug(f"Wait element fill: Expected value '{expected_value}' - Text is correct: {text_is_correct}")
        return text_is_correct


    def compare_numeric_values(self, current_value, user_value):
        """Compares two numeric values, ignoring formatting differences.
        [Internal]
        :param current_value:
        :param user_value:
        :return:
        """
        unmasked_current_value = re.sub(r'[\,\.]', '', self.remove_mask(current_value).strip())
        unmasked_user_value = re.sub(r'[\,\.]', '', self.remove_mask(user_value).strip())

        if unmasked_current_value.isnumeric() and unmasked_user_value.isnumeric():
            if float(unmasked_current_value) == float(unmasked_user_value):
                return True


    def process_input_element(self, field, selenium_input, user_value, value_type, initial_layers):
        """
        Inputs the value in opened grid cell.

        [Internal]
        :param field: Grid list item
        :param selenium_input: input element
        :param user_value: value to be inputted
        :param value_type: type of the value (N, C)
        :param initial_layers: initial number of layers on screen
        :return:
        """
        logger().info(f"Sending keys: {user_value}")
        type_input_key = 2
        memo_field = field[9]
        layers_selector = self.get_layer_selector(field)

        #get text input container
        container_input = self.get_container_selector('wa-text-input', select_all=False)
        container_selenium = self.soup_to_selenium(container_input)

        #get input value type if not recived by x3 dictionary
        if not value_type:
            value_type = self.value_type(container_input.get('type'))

        check_mask = self.check_mask(container_selenium)
        # remove mask if exists and valtype is numeric
        if check_mask and value_type == 'N':
            user_value = self.remove_mask(user_value)

        #get length of field before input
        lenfield = len(self.get_element_value(selenium_input()))
        len_user_value = len(user_value)
        input_container_id = self.get_current_container().get("id")

        self.try_send_keys(selenium_input, user_value, type_input_key)
        self.wait_blocker()

        #if memo field
        if memo_field:
            self.SetButton('Ok')

        # ensure modal is closed. if True is closed
        cell_is_closed = self.wait_element_timeout(term='wa-dialog', scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                position=initial_layers + 1, timeout=5,
                                                presence=False, main_container='body', check_error=False) or \
                        self.get_current_container().get("id") != input_container_id

        if lenfield > len_user_value:
            # if cell is still opened, try close
            if not cell_is_closed:
                logger().debug("Cell is still opened, trying to close it.")
                current_layer = self.check_layers(layers_selector)
                self.close_cell(field, current_layer, element=selenium_input(), initial_container_id=input_container_id)


    def get_grid_cell(self, column=None, grid_number=1, row=1, field_to_label=None, position=1, duplicate_fields=[]):
        """
        [Internal]

        Get a cell of the grid, based on the column and row informed.

        :param column: The column that must be selected.
        :param grid_number: Which grid should be used when there are multiple grids on the same screen. - **Default:** 1
        :param row: The row that must be selected  - **Default:** 1
        :param field_to_label: A dictionary containing the field labels.
        :param position: Position which element is located. - **Default:** 1
        :param duplicate_fields: A list of fields that have the same label.
        """
        column_index = None

        if '_' in column:
            column_normalized = column.upper()
            if column_normalized in field_to_label:
                column_name = field_to_label[column_normalized].lower().strip()
            else:
                logger().info(f'{column} not found in x3 dictionaries. Please check field name.')
        else:
            column_name = column.lower().strip()

        column_cell = None
        page_down_count = 0
        row_element = None
        filtered_grid = []
        rows = []
        grid_header_index = None

        logger().debug(f"Getting grid cell: Column '{column}'")

        try:
            endtime = time.time() + self.config.time_out

            while endtime > time.time() and column_cell is None:
                # get grids on the screen
                grids = self.get_grid(grid_list=True)
                filtered_grids = self.filter_grids_with_headers(grids)
                if len(filtered_grids) > grid_number:
                    filtered_grid = filtered_grids[grid_number]

                    # get all rows from the grid
                    rows = self.execute_js_selector('tbody tr', self.soup_to_selenium(filtered_grid)) or []

                if rows:
                    if row is not None:
                        # if shoewed lines is less than the row number, check obscured lines
                        if len(rows) <= row:
                            grid_lenght = self.lenght_grid_lines(filtered_grid)
                            if grid_lenght > row:
                                row_element, page_down_count = self.get_obscure_gridline(filtered_grid, row)
                        else:
                            row_element = rows[row]
                    else:
                        row_element = self.get_selected_row(rows) or next(iter(rows), None)

                    if row_element:
                        columns_element = row_element.find_elements(By.CSS_SELECTOR, 'td')
                        grid_header_index = self.get_headers_from_grids(filtered_grid, column, position, duplicate_fields)

                    # get column index from header index
                    if grid_header_index:
                        # try remove spaces from column name to find match
                        if column_name not in grid_header_index[0]:
                            column_name_match = next(
                                (x for x in grid_header_index[0].keys()
                                 if re.sub(r'\s+', '', column_name) in re.sub(r'\s+', '', x)),
                                ''
                            )
                            if column_name_match:
                                column_name = column_name_match
                        if column_name in grid_header_index[0]:
                            column_index = grid_header_index[0][column_name]
                            column_cell = columns_element[column_index]

            if not filtered_grid:
                self.log_error(f'couldn\'t find grid number {grid_number + 1} on the screen.')

            if (row is not None) and (row > len(rows) - 1 or row < 0) and not column_cell:
                self.log_error(f"Couldn't select the specified row: {row + 1}")

            if column_index is None:
                self.log_error(f"Couldn't find column '{column}' in grid {grid_number + 1}")

            return column_cell, page_down_count

        except (TypeError, KeyError, InvalidElementStateException, NoSuchElementException) as e:
            self.log_error(f"Couldn't find column '{column}' in grid {grid_number + 1}. Error: {str(e)}")

    def select_grid_cell(self, grid_cell):
        try:
            self.scroll_to_element(grid_cell)
            self.click(grid_cell, click_type=enum.ClickType.ACTIONCHAINS)
            self.set_element_focus(grid_cell)

            endtime = time.time() + self.config.time_out
            while time.time() < endtime and not self.selected_cell(grid_cell):
                logger().debug('Trying to select cell in grid!')
                self.select_cell(grid_cell)
        except Exception as e:
            logger().debug(f"Couldn't select grid cell. Exception: {e}")


    def filter_grids_with_headers(self, grids):
        """
        [Internal]
        Filters grids that have headers.
        :param grids: list of grid elements
        :return: list of grids with headers
        """
        grids_with_headers = []
        for grid in grids:
            headers = self.get_headers_from_grids(grid)
            if headers:
                grids_with_headers.append(grid)
        return grids_with_headers if grids_with_headers else grids


    def check_value_type(self, value, valtype):
        """
        [Internal]

        Checks the value type and returns the value formatted.

        :param value: The value that must be checked.
        :type value: str
        :param valtype: The type of the value.
        :type valtype: str

        :return: The formatted value.
        :rtype: str

        Usage:

        >>> # Calling the method:
        >>> formatted_value = self.check_value_type("000001", "N")
        """
       
        return self.remove_mask(value, valtype)


    def get_grid_input_element(self):
        """
        [Internal]

        Returns the input element of the grid.

        :param element: The element that must be checked.
        :type element: Selenium object

        :return: The input element of the grid.
        :rtype: Selenium object
        """
        grid_inputs_selectors = "wa-text-input, wa-combobox"

        # text_input = self.get_input_container(selector='wa-text-input')
        input_container = self.get_container_selector(selector=grid_inputs_selectors, select_all=False)
        if input_container:
            return (
                    self.return_combo_object(input_container)
                    or
                    next(iter(self.execute_js_selector('input, textarea', self.soup_to_selenium(input_container))), None)
            )

    def get_column_index(self, field=None, columns=None, field_to_label=None, position=1, duplicate_fields=[]):
        """
        [Internal]

        Returns the index of the column in the grid.
        
        :param field: The field that must be found.
        :type field: str    
        :param columns: The columns of the grid.
        :type columns: list
        :param field_to_label: A dictionary containing the field labels.
        :type field_to_label: dict
        :param duplicate_fields: A list of fields that have the same label.
        :type duplicate_fields: list

        :return: The index of the column in the grid.
        :rtype: str

        Usage:

        >>> # Calling the method:
        >>> column = self.get_column_index("A1_COD", columns, field_to_label, duplicate_fields)
        """
        position -= 1
        columns_labels = None
        column_name = field_to_label[field].lower().strip() if '_' in field else field.lower().strip()

        try:
            columns_labels = list(filter(lambda x: column_name == x[1].lower().strip(), enumerate(columns)))
        except KeyError:
            self.log_error("Couldn't find column '" + field + "' in sx3 file. Try with the field label.")

        if columns_labels and len(columns_labels) > 1:
            if len(duplicate_fields) > 1 and duplicate_fields[0] == column_name:
                index = next(iter(list(filter(lambda x: x[0] == duplicate_fields[1]-1, columns_labels))), None)
                if index:
                    return index[0]
            else:
                return columns_labels[position][0]

        try:
            return columns.index(column_name)
        except ValueError:
            self.log_error(f"Couldn't find column '{field}' in the provided columns list.")
        return None

    @count_time
    def open_cell(self, field, layers, element):
        """Open grid cell for editing

        :param field: grid field list item
        :param layers: initial layers number
        :param element: cell modal opened
        :return:
        """

        cell_opened = False

        endtime = time.time() + self.config.time_out / 3
        while (time.time() < endtime and not cell_opened):
            logger().debug('Trying open cell in grid!')
            self.select_grid_cell(element)

            self.toggle_cell(element)

            if(field[1] == True):
                    break

            cell_opened = self.wait_element_timeout(term='wa-dialog',
                                      scrap_type=enum.ScrapType.CSS_SELECTOR,
                                      position=layers + 1,
                                      timeout=4,
                                      main_container='body')

        if cell_opened:
            return True


    def close_cell(self, field, layer, element, initial_container_id=None):
        """Close opened grid cell

        :param field: grid field list item
        :param layer: initial layers number
        :param element: callable that returns the grid input element to be toggled.
                        It should be passed as a method/lambda (e.g. selenium_input).
        :param initial_container_id: id of the container that had the input element before trying to close the cell.
                                    Used to check if the cell was closed by verifying if the input element's container changed.
        :return:
        """

        success = False
        attempt = 0

        endtime = time.time() + self.config.time_out / 3
        while (time.time() < endtime and not success):
            attempt += 1

            self.toggle_cell(element)

            if(field[1] == True):
                logger().debug('Skipping close-cell validation because field value is boolean True.')
                break

            time.sleep(1)
            layers_are_different = self.check_layers('wa-dialog') != layer

            if not layers_are_different:
                logger().debug(f"Layers not changed after toggle attempt. Waiting for to be closed. Attempt: {attempt}")

                self.wait_element_timeout(term='wa-dialog', scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                    position=layer, timeout=5, presence=False,
                                                    main_container='body', check_error=False)

                if initial_container_id and self.get_current_container().get('id') != initial_container_id:
                    logger().debug("Container changed from initial. Assuming cell is already closed.")
                    success = True
                    break
            else:
                success = True

        logger().debug(f'Close cell validation result after attempt {attempt}: {success}')

        if success:
            logger().debug('Grid cell closed successfully.')
        else:
            logger().debug(
                f"Couldn't close grid cell after {attempt} attempt(s). "
                f"Expected layer {layer} (wa-dialog) to be closed, but it is still present."
            )


    def toggle_cell(self, element):
        try:
            logger().debug("Trying to toggle cell in grid.")
            ActionChains(self.driver).move_to_element(element).send_keys(Keys.ENTER).perform()
        except Exception:
            try:
                self.send_keys(element, Keys.ENTER)
            except Exception as e:
                logger().debug(f"Couldn't send ENTER key to close grid cell. Exception: {e}")

    def select_cell(self, element):

        endtime = time.time() + self.config.time_out / 3
        while time.time() < endtime and not self.selected_cell(element):
            logger().debug('Trying to select cell in grid!')
            self.scroll_to_element(element)
            self.click(element,click_type=enum.ClickType.ACTIONCHAINS)
            self.set_element_focus(element)
            self.wait_blocker()
            time.sleep(1)

    def selected_cell(self, element):
        """
        [Internal]
        """
        return element.get_attribute('class').lower().strip() == 'selected-cell'

    def has_selected_cell(self, row_element):
        """
        [Internal]
        Checks if a row element has any selected cell.
        
        :param element: Row element to check
        :return: True if row has a selected cell, False otherwise
        """
        return bool(row_element.find_elements(By.CSS_SELECTOR, "td.selected-cell"))

    def get_selenium_column_element(self, xpath):
        """
        [Internal]

        Tries to get the selenium element out of a grid column.
        Workaround method to be used instead of a lambda function on fill_grid method.

        :param xpath: The xpath to the column.
        :type xpath: str

        Usage:

        >>> #  Calling the method:
        >>> self.get_selenium_column_element(xpath)
        """
        try:
            return self.driver.find_element(By.XPATH, xpath)
        except:
            return False

    def try_recover_lost_line(self, field, grid_id, row, headers, field_to_label):
        """
        [Internal]

        Tries to recover the position if a new line is lost.

        Workaround method to keep trying to get the right row fill_grid method.

        :param field: An item from the grid's input queue
        :type field: List of values
        :param grid_id: The grid's ID
        :type grid_id: str
        :param row: The current row
        :type row: Beautiful Soup object
        :param headers: List of dictionaries with each grid's headers
        :type headers: List of Dictionaries
        :param field_to_label: Dictionary from the x3 containing the field to label relationship.
        :type field_to_label: Dict

        Usage:

        >>> # Calling the method:
        >>> self.try_recover_lost_line(field, grid_id, row, headers, field_to_label)
        """
        ret = None
        endtime = time.time() + self.config.time_out
        while(time.time() < endtime and not ret):
            if self.config.debug_log:
                logger().debug("Recovering lost line")
            while ( time.time() < endtime and int(row.attrs["id"]) < self.grid_counters[grid_id]):
                self.new_grid_line(field, False)
                row = self.get_selected_row(self.get_current_DOM().select(f"#{grid_id} tbody tr"))

            columns = row.select("td")
            if columns:
                if "_" in field[0]:
                    column_name = field_to_label[field[0]]
                else:
                    column_name = field[0]

                column_name = column_name.lower()

                if column_name not in headers[field[2]]:
                    self.log_error(f"{self.language.messages.grid_column_error} Coluna: '{column_name}' Grid: '{headers[field[2]].keys()}'")

                column_number = headers[field[2]][column_name]
                xpath = xpath_soup(columns[column_number])
                ret = self.get_selenium_column_element(xpath)

        return ret

    def check_grid(self, field, x3_dictionaries, get_value=False, position=0):
        """
        [Internal]

        Checks the grid cell with the passed parameters.

        :param field: An item from the grid's check queue
        :type field: List of values
        :param x3_dictionaries: Tuple of dictionaries containing information extracted from x3.
        :type x3_dictionaries: Tuple of dictionaries
        :param get_value: Boolean value if check_grid should return its value.
        :type get_value: bool

        :return: If get_value flag is True, it will return the captured value.
        :return type: str

        Usage:

        >>> # Calling the method:
        >>> self.check_grid([0, "A1_COD", "000001", 0], x3_dictionaries, False)
        """
        text = ""
        field_to_label = {}
        field_column = field[1]
        value = field[2]
        grid_number = field[3]
        row = field[0]
        ignore_case = field[5]
        selenium_column = None
        down_loop = 0

        if '_' in field_column:
            x3_dictionaries = self.get_x3_dictionaries([field_column])
            field_to_label, _ = self.extract_field_info(x3_dictionaries)

        endtime = time.time() + self.config.time_out
        while time.time() < endtime and not selenium_column:
            selenium_column, down_loop = self.get_grid_cell(column=field_column, row=row, grid_number=grid_number, field_to_label=field_to_label, position=position)

        if selenium_column:
            text = selenium_column.text.strip()

            logger().info(f"Collected value: {text}")
            if get_value:
                return text

        field_name = f"({row}, {field_column})"

        for i in range(down_loop):
            ActionChains(self.driver).key_down(Keys.PAGE_UP).perform()
            time.sleep(0.5)

        if ignore_case:
            self.log_result(field_name, value.lower(), text.lower())
        else:
            self.log_result(field_name, value, text)


    def get_status_color(self, sl_object):
        colors = {
            "branco":   "White",
            "verde":    "Green",
            "amarelo":  "Yellow",
            "vermelho": "Red",
            "azul":     "Blue"
        }
        style = sl_object.get_attribute('style')
        status = next(iter(list(filter(lambda x: x in style, colors))), None)
        if status:
            return colors[status]


    def _scroll_and_collect_grid_lines(self, grid, row_num=None):
        """
        [Internal]
        Scrolls through grid and collects all line texts.
        If row_num is provided, captures the row element when found.
        Returns tuple: (before_texts, row_element, down_count)
        """
        grid_lines = lambda: self.execute_js_selector('tbody tr', self.soup_to_selenium(grid))
        after_texts = []
        down_count = 0
        last_line_selected = False
        row_element = None

        time.sleep(0.5)        

        if grid_lines():
            first_line = lambda: next(iter(grid_lines()))
            last_line = lambda: next(reversed(grid_lines()))
            
            # Click first line
            self.select_tr(first_line())
            ActionChains(self.driver).key_down(Keys.SHIFT).key_down(Keys.HOME).perform()

            before_texts = list(filter(lambda x: hasattr(x, 'text'), grid_lines()))
            before_texts = list(map(lambda x: x.text, before_texts))
            logger().debug(f"Initial visible lines: {len(before_texts)}")
            
            # Scroll and collect all lines with PAGE_DOWN
            endtime = time.time() + self.config.time_out
            while endtime > time.time() and \
                    next(reversed(after_texts), None) != next(reversed(before_texts), None) and \
                    not last_line_selected:

                after_texts = list(map(lambda x: x.text, grid_lines()))

                for i in after_texts:
                    if i not in before_texts:
                        before_texts.append(i)

                # If looking for specific row and found it, capture the element
                if row_num is not None and len(before_texts) > row_num and row_element is None:
                    row_element = next(iter(list(filter(lambda x: x.text == before_texts[row_num], grid_lines()))), None)
                    logger().debug(f"Row found during scroll")
                    break

                ActionChains(self.driver).key_down(Keys.PAGE_DOWN).perform()
                down_count += 1
                self.wait_blocker()

                after_texts = list(map(lambda x: x.text, grid_lines()))
                last_line_selected = self.has_selected_cell(row_element=last_line())

            # After PAGE_DOWN reaches the end, try DOWN arrow to catch remaining lines
            if not row_element:  # Only if we haven't found the target row yet
                logger().debug("Checking for additional lines with DOWN arrow")
                additional_lines_found = True
                while additional_lines_found and endtime > time.time():
                    ActionChains(self.driver).key_down(Keys.DOWN).perform()
                    down_count += 1
                    self.wait_blocker()
                    
                    after_down = list(map(lambda x: x.text, grid_lines()))
                    
                    # Check if new lines appeared
                    additional_lines_found = False
                    for i in after_down:
                        if i not in before_texts:
                            before_texts.append(i)
                            additional_lines_found = True
                            logger().debug(f"Found additional line with DOWN: {down_count}")
                    
                    # If looking for specific row and found it
                    if row_num is not None and len(before_texts) > row_num and row_element is None:
                        row_element = next(iter(list(filter(lambda x: x.text == before_texts[row_num], grid_lines()))), None)
                        logger().debug(f"Target row found with DOWN arrow")
                        break
                    
                    # Stop if no new lines were found
                    if not additional_lines_found:
                        break

            if row_num is None:
                ActionChains(self.driver).key_down(Keys.SHIFT).key_down(Keys.HOME).perform()

        return before_texts, row_element, down_count

    def select_tr(self, first_line):
        """
        [Internal]

        Selects the first visible row in the grid.

        :param first_line: First row element of the grid.
        :type first_line: Selenium object
        """
        success = False    

        endtime = time.time() + self.config.time_out        
        while endtime > time.time() and not success:
            self.click(element=first_line, click_type=enum.ClickType(3))
            time.sleep(0.5)            
            success = self.has_selected_cell(row_element=first_line)

    def get_obscure_gridline(self, grid, row_num=0):
        """
        [Internal]
        :param grid:
        :param row_num:
        :return obscured row based in row number:
        """
        logger().debug(f"Starting search for row {row_num+1}")
        before_texts, row_element, down_count = self._scroll_and_collect_grid_lines(grid, row_num)

        logger().debug(f"Text row: {row_element.text}")
        
        msg_success = 'Search completed. ' if row_element else f"Row {row_num+1} doesn't found! "
        msg_success += f"Total lines collected: {len(before_texts)}, down_count: {down_count}"
        
        logger().debug(msg_success)
        return row_element, down_count

    def check_grid_memo(self, element):
        """
        [Internal]
        :param element:
        :return:
        """
        term = ".dict-tmultiget" if self.webapp_shadowroot() else "textarea"
        self.soup_to_selenium(element).click() if type(element) == Tag else element.click()

        ActionChains(self.driver).key_down(Keys.ENTER).perform()
        container = self.get_current_container()
        textarea = next(iter(container.select(term)), None)

        if self.webapp_shadowroot() and textarea:
            textarea = next(iter(self.execute_js_selector('textarea', self.soup_to_selenium(textarea))))
            content = self.driver.execute_script(f"return arguments[0].value",textarea).strip()
        else:
            content = self.driver.execute_script(f"return arguments[0].value",self.driver.find_element(By.XPATH, xpath_soup(textarea))).strip()

        self.SetButton('Ok')

        return content

    def check_grid_error(self, grid, headers, column_name, rows, columns, field):
        """
        [Internal]

        """
        error = False

        if not grid:
            self.log_error("Couldn't find grids.")
            error = True

        if not error and column_name not in headers[field[3]]:
            self.log_error(f"{self.language.messages.grid_column_error} Coluna: '{column_name}' Grid: '{headers[field[3]].keys()}'")
            error = True

        if not error and not columns:
            self.log_error("Couldn't find columns.")

        if not error and not rows:
            self.log_error("Couldn't find rows.")
            error = True

        return


    def new_grid_line(self, field, add_grid_line_counter=True):
        """
        [Internal]

        Creates a new line on the grid.

        :param field: An item from the grid's input queue
        :type field: List of values
        :param add_grid_line_counter: Boolean if counter should be incremented when method is called. - **Default:** True
        :type add_grid_line_counter: bool

        Usage:

        >>> # Calling the method:
        >>> self.new_grid_line(["", "", 0, True])
        """
        grids = ''
        endtime = time.time() + self.config.time_out
        self.down_loop_grid = True
        logger().debug('New grid line')
        while(not grids and time.time() < endtime):
            soup = self.get_current_DOM()

            containers = self.get_current_container()
            if containers:
                containers = self.zindex_sort(containers, True)
                container = next(iter(containers), None) if isinstance(containers, list) else containers
                if container:
                    term = self.grid_selectors['new_web_app'] if self.webapp_shadowroot() else ".tgetdados, .tgrid"
                    grids = self.filter_displayed_elements(container.select(term))
                    grids = self.filter_active_tabs(grids) if self.webapp_shadowroot() else grids

            time.sleep(1)

        if grids:
            if field[2] > len(grids):
                self.log_error(self.language.messages.grid_number_error)

            if self.webapp_shadowroot():
                shadowroot_tr = lambda: self.execute_js_selector('tbody tr', self.soup_to_selenium(grids[field[2]]))

            rows = shadowroot_tr() if self.webapp_shadowroot() else grids[field[2]].select("tbody tr")
            row = self.get_selected_row(rows)
            if row:
                columns = self.execute_js_selector('td', self.soup_to_selenium(grids[field[2]])) if self.webapp_shadowroot() else row.select("td")
                if columns:
                    second_column = lambda: (
                    columns[1]) if self.webapp_shadowroot() else self.driver.find_element(By.XPATH,
                        xpath_soup(columns[1]))
                    self.driver.execute_script("$('.horizontal-scroll').scrollLeft(-400000);")
                    self.set_element_focus(second_column())

                    try:
                        ActionChains(self.driver).move_to_element(second_column()).send_keys(Keys.DOWN).perform()
                    except MoveTargetOutOfBoundsException:
                        ActionChains(self.driver).send_keys(Keys.DOWN).perform()

                    if self.webapp_shadowroot():
                        endtime = time.time() + self.config.time_out
                        while (time.time() < endtime and not (len(shadowroot_tr()) > len(rows))):
                            logger().debug("Waiting for the new line to show")
                            time.sleep(1)

                    if (add_grid_line_counter):
                        self.add_grid_row_counter(grids[field[2]])
                else:
                    self.log_error("Couldn't find columns.")
            else:
                self.log_error("Couldn't find rows.")
        else:
            self.log_error("Couldn't find grids.")

    def ClickGridCell(self, column, row_number=1, grid_number=1):
        """
        Clicks on a Cell of a Grid.

        :param column: The column that should be clicked.
        :type column: str
        :param row_number: Grid line that contains the column field to be checked.- **Default:** 1
        :type row_number: int
        :param grid_number: Grid number of which grid should be checked when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int

        Usage:

        >>> # Calling the method:
        >>> oHelper.ClickGridCell("Product", 1)
        """
        grid_number -= 1
        row_number -= 1
        field_to_label = None

        if '_' in column:
            x3_dictionaries = self.get_x3_dictionaries([column.upper()])
            field_to_label, _ = self.extract_field_info(x3_dictionaries)

        logger().info(f"Clicking on grid cell: {column}")

        grid_cell, _ = self.get_grid_cell(column=column, row=row_number, grid_number=grid_number, field_to_label=field_to_label)
        self.set_grid_focus(grid_number)
        self.select_grid_cell(grid_cell)

    def filter_non_obscured(self, elements, grid_number):
        """
        [Internal]

        Filters overlapping elements, returning the topmost element by z-index when elements share the same position.

        :param elements: List of BeautifulSoup elements to filter.
        :type elements: list
        :param grid_number: Index of the reference element in the list.
        :type grid_number: int

        :return: Filtered list of elements and a boolean indicating if overlap was detected.
        :rtype: tuple(list, bool)
        """
        same_position = []

        main_element = self.soup_to_selenium(elements[grid_number])
        x, y = main_element.location['x'], main_element.location['y']

        for element in elements:
            selenium_element = self.soup_to_selenium(element)

            if x == selenium_element.location['x'] and y == selenium_element.location['y'] and \
                    not main_element == selenium_element:
                same_position.append(element)

        if same_position:
            same_position.append(elements[grid_number])
            return [next(iter(list(self.zindex_sort(same_position, reverse=True))))], True

        return elements, False


    def filter_active_tabs(self, object):
        """
        [Internal]

        Filters elements, returning only those whose parent `wa-tab-page` is currently active.

        :param object: A single element or list of elements to filter.
        :type object: BeautifulSoup object or list

        :return: Filtered element(s) whose parent tab-page is active, or an empty list if none.
        """
        if not object:
            return []

        if isinstance(object, list):
            filtered_object = list(
                filter(lambda x: hasattr(x.find_parent('wa-tab-page'), 'attrs') if x else None, object))

            if filtered_object:
                activated_objects = list(filter(lambda x: 'active' in x.find_parent('wa-tab-page').attrs, object))
                activated_tabs = list(map(lambda x: x.find_parent('wa-tab-page'), activated_objects))
                for i, j in enumerate(activated_tabs[:-1]):
                    if j != activated_tabs[i+1]:
                        parents_folders = list(filter(lambda x: 'data-advpl' and "caption" in x.attrs and x['caption'] and x['data-advpl'] == 'tfolderpage', j.find_parents('wa-tab-page')))
                        prev_siblings = list(map(lambda x: x.find_previous_siblings("wa-tab-page"), parents_folders))
                        next_siblings = list(map(lambda x: x.find_next_siblings("wa-tab-page"), parents_folders))
                        is_same_layer = list(filter(lambda x: activated_tabs[i+1] in prev_siblings[x[0]] or activated_tabs[i+1] in next_siblings[x[0]], enumerate(parents_folders)))
                        if is_same_layer:
                            activated_objects.pop(i)
                return activated_objects
            else:
                filtered_object = next(iter(object))
                if filtered_object.name == 'wa-tgrid':
                    return [filtered_object]
                return object

        elif isinstance(object, Tag):
            if hasattr(object.find_parent('wa-tab-page'), 'attrs'):
                return object if 'active' in object.find_parent('wa-tab-page').attrs else None
            elif hasattr(object, 'opened') and 'opened' in object.attrs:
                panels_object = object.select('.dict-tscrollarea')
                if panels_object:
                    filtered_object = next(iter(panels_object))
                    if filtered_object.contents:
                        return next(iter(filtered_object.contents))


    def ClickGridHeader( self, column = 1, column_name = '', grid_number = 1):
        """
        Clicks on a Cell of a Grid Header.

        :param column: The column index that should be clicked.
        :type column: int
        :param column_name: The column name that should be clicked.
        :type column_name: str
        :param grid_number: Grid number of which grid should be checked when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int

        Usage:

        >>> # Calling the method:
        >>> oHelper.ClickGridHeader(column = 1 , grid_number =  1)
        >>> oHelper.ClickGridHeader(column_name = 'Código' , grid_number =  1)
        >>> oHelper.ClickGridHeader(column = 1 , grid_number =  2)
        """
        grid_number -= 1
        column -=1 if column > 0 else 0
        header = None
        column_number = None

        self.wait_element(term=f".tgetdados tbody tr, .tgrid tbody tr, .tcbrowse, {self.grid_selectors['new_web_app']}", scrap_type=enum.ScrapType.CSS_SELECTOR)
        grid = self.get_grid(grid_number)
        header = self.get_headers_from_grids(grid)

        if not column_name:

            if self.webapp_shadowroot():
                column_element_selenium = self.execute_js_selector('thead label', self.soup_to_selenium(grid))[column]
                if not column_element_selenium.text:
                    column_element_selenium = self.execute_js_selector('thead th', self.soup_to_selenium(grid))[column]
                self.wait.until(EC.visibility_of((column_element_selenium)))
            else:
                column_element = grid.select('thead label')[column].find_parent('th')
                column_element_selenium = self.soup_to_selenium(column_element)
                self.wait_until_to(expected_condition="element_to_be_clickable", element=column_element,
                                   locator=By.XPATH)

            self.set_element_focus(column_element_selenium)
            column_element_selenium.click()
        else:
            column_name =column_name.lower()

            if column_name in header[grid_number]:
                column_number = header[grid_number][column_name]
            else:
                grid = self.return_grid_by_index(column_name)
                header = self.get_headers_from_grids(grid)
                column_number = header[0][column_name]

            if self.webapp_shadowroot():
                column_element_selenium = self.execute_js_selector('thead label', self.soup_to_selenium(grid))[column_number]
                if column_element_selenium:
                    self.wait.until(EC.visibility_of((column_element_selenium)))
            else:
                column_element = grid.select('thead label')[column_number].find_parent('th')
                column_element_selenium = self.soup_to_selenium(column_element)
                self.wait_until_to(expected_condition="element_to_be_clickable", element=column_element,
                                   locator=By.XPATH)

            if column_element_selenium:
                self.set_element_focus(column_element_selenium)

                self.click(column_element_selenium)

    def return_grid_by_index(self, column_name):
        """
        [Internal]
        """

        grids = self.get_grid(grid_list=True)

        header_index = self.return_header_index(column_name)

        if header_index:
            return grids[header_index]

    def return_header_index(self, column_name=None, headers=None):
        """
        [Internal]
        """

        grids = self.get_grid(grid_list=True)

        if not headers:
            headers = self.get_headers_from_grids(grids)

        if column_name and headers:
            header = next(iter(list(filter(lambda x: column_name.lower() in x, headers))), None)
            if not header: # if not find header, do inverse search with regex in headers keys'
                column_name =  re.sub(' ', '', column_name).lower()
                for hd in headers:
                    header = next(iter(list(filter(lambda x: column_name in re.sub(' ', '', x).lower(), hd.keys()))), None)
                    if header:
                        header = next(iter(list(filter(lambda x: header.lower() in x, headers))), None)
                        break

        if header:
            return headers.index(header)

    def search_column_index(self, grid, column):

        if self.webapp_shadowroot():
            column_enumeration = list(enumerate(self.execute_js_selector('thead label', self.soup_to_selenium(grid))))
            chosen_column = list(filter(lambda x: column.lower().strip() == x[1].text.lower().strip(),
                                        column_enumeration))

        else:
            column_enumeration = list(enumerate(grid.select("thead label")))
            chosen_column = next(iter(list(filter(lambda x: column in x[1].text, column_enumeration))), None)

        if chosen_column:
            column_index = chosen_column[0]
        else:
            self.log_error("Couldn't find chosen column.")

        return column_index

    def get_x3_dictionaries(self, fields):
        """
        [Internal]

        Generates the dictionaries with field comparisons from the x3 file,

        Dictionaries:Field to Type, Field to Size, Field to Title.

        :param fields: List of fields that must be located in x3.
        :type fields: List of str

        :return: The three x3 dictionaries in a Tuple.
        :trype: Tuple of Dictionary

        Usage:

        >>> # Calling the method:
        >>> x3_dictionaries = self.get_x3_dictionaries(field_list)
        """
        prefixes = list(set(map(lambda x:x.split("_")[0] + "_" if "_" in x else "", fields)))
        regex = self.generate_regex_by_prefixes(prefixes)

        #caminho do arquivo csv(SX3)
        path = os.path.join(os.path.dirname(__file__), self.replace_slash(r'core\\data\\sx3.csv'))

        #DataFrame para filtrar somente os dados da tabela informada pelo usuário oriundo do csv.
        data = pd.read_csv(path, sep=';', encoding='latin-1', header=None, on_bad_lines='error',
                        index_col='Campo', names=['Campo', 'Tipo', 'Tamanho', 'Titulo', 'Titulo_Spa', 'Titulo_Eng', None], low_memory=False)
        df = pd.DataFrame(data, columns=['Campo', 'Tipo', 'Tamanho', 'Titulo', 'Titulo_Spa', 'Titulo_Eng', None])
        df = df.copy()
        if not regex:
            df_filtered = df.query("Tipo=='C' or Tipo=='N' or Tipo=='D' ")
        else:
            df_filtered = df.filter(regex=regex, axis=0)

        if self.config.language == "es-es":
            df_filtered.Titulo = df_filtered.loc[:,('Titulo_Spa')].str.strip()
        elif self.config.language == "en-us":
            df_filtered.Titulo = df_filtered.loc[:,('Titulo_Eng')].str.strip()
        else:
            df_filtered.Titulo = df_filtered.loc[:,('Titulo')].str.strip()

        df_filtered.index = df_filtered.index.map(lambda x: x.strip())

        dict_ = df_filtered.to_dict()

        return (dict_['Tipo'], dict_['Tamanho'], dict_['Titulo'])

    def generate_regex_by_prefixes(self, prefixes):
        """
        [Internal]

        Returns a regex string created by combining all field prefixes.

        :param prefixes: Prefixes of fields to be combined in a regex.
        :type prefixes: List of str

        Usage:

        >>> # Calling the method:
        >>> regex = self.generate_regex_by_prefixes(field_prefixes)
        """
        filtered_prefixes = list(filter(lambda x: x != "", prefixes))
        regex = ""
        for prefix in filtered_prefixes:
            regex += "^" + prefix + "|"

        return regex[:-1]

    def get_headers_from_grids(self, grids, column_name='', position=0, duplicate_fields=[]):
        """
        [Internal]

        Returns the headers of each grid in *grids* parameter.

        :param grids: The grids to extract the headers.
        :type grids: List of BeautifulSoup objects

        :return: List of Dictionaries with each header value and index.
        :rtype: List of Dict

        Usage:

        >>> # Calling the method:
        >>> headers = self.get_headers_from_grids(grids)
        """

        headers = []
        labels = None
        index = []
        labels_list= []

        if isinstance(grids, list):
            for item in grids:
                labels = self.driver.execute_script("return arguments[0].shadowRoot.querySelectorAll('thead tr label')",
                                                                    self.soup_to_selenium(item))
                if labels:
                    keys = list(map(lambda x: x.text.strip().lower(), labels))
                    labels_list.append(keys)
                    values = list(map(lambda x: x[0], enumerate(labels)))
                    headers.append(dict(zip(keys, values)))

        elif self.webapp_shadowroot():
            labels = self.driver.execute_script("return arguments[0].shadowRoot.querySelectorAll('thead tr label')",
                                       self.soup_to_selenium(grids))

            if labels:
                keys = list(map(lambda x: x.text.strip().lower(), labels))
                labels_list.append(keys)
                values = list(map(lambda x: x[0], enumerate(labels)))
                headers.append(dict(zip(keys, values)))

        if column_name or column_name == '':
            if duplicate_fields:
                duplicated_key = str(duplicate_fields[0]).lower()
                duplicated_value = duplicate_fields[1]-1 if duplicate_fields[1] > 0 else 0
            else:
                duplicated_key = column_name.lower()
                duplicated_value = position-1 if position > 0 else 0

            for labels in labels_list:
                for idx, value in enumerate(labels):
                    if value == duplicated_key:
                        index.append(idx)
                if len(index) > 1:
                    for header in headers:
                        if duplicated_key in header:
                            header[duplicated_key] = duplicated_value if duplicate_fields else index[duplicated_value]
                index = []

        return headers

    def add_grid_row_counter(self, grid):
        """
        [Internal]

        Adds the counter of rows to the global dictionary.

        :param grid: The grid whose rows are being controlled.
        :type grid: BeautifulSoup object.

        Usage:

        >>> # Calling the method:
        >>> self.add_grid_row_counter(grid)
        """
        grid_id = grid.attrs["id"]

        if grid_id not in self.grid_counters:
            self.grid_counters[grid_id] = 0
        else:
            self.grid_counters[grid_id]+=1

    def wait_element_is_not_displayed(self, element_soup, timeout = 5 , step=0.3):
        """
        [Internal]

        Wait element.is_displayed() return false
        :param element_soup: The element soup.
        :type element_soup: BeautifulSoup object.
        :param timeout: The maximum amount of time of wait. - **Default:** 5.0
        :type timeout: float
        :param step: The amount of time each step should wait. - **Default:** 0.1
        :type step: float

        Usage:

        >>> # Calling the method:
        >>> self.wait_element_is_not_displayed(soup_element, 10, 0.5)
        """
        endtime = time.time() + timeout
        try:
            logger().debug('Waiting for element to disappear')
            while(self.element_is_displayed(element_soup) and time.time() <= endtime):
                time.sleep(step)
        except Exception:
            return

    def wait_element_is_focused(self, element_selenium = None, time_out = 5, step = 0.1):
        """
        [Internal]

        Waits until the element receives focus.

        :param element_selenium: Lambda or callable returning the Selenium element to check.
        :param time_out: Maximum time in seconds to wait. - **Default:** 5
        :type time_out: float
        :param step: Time in seconds between each check. - **Default:** 0.1
        :type step: float
        """
        endtime = time.time() + time_out
        while( element_selenium and time.time() < endtime and self.switch_to_active_element() != element_selenium() ):
            time.sleep(step)

    def switch_to_active_element(self):
        """
        [Internal]
        Call switch_to_active_element method
        """
        try:
            return self.driver.switch_to.active_element
        except NoSuchElementException:
            return None
        except Exception as e:
            logger().debug(f"Warning switch_to.active_element exception : {str(e)}")
            return None

    def wait_element(self, term, scrap_type=enum.ScrapType.TEXT, presence=True, position=0, optional_term=None, main_container=".tmodaldialog,.ui-dialog,wa-dialog", check_error=True, twebview=False, second_term=None):
        """
        [Internal]

        Waits until the desired element is located on the screen.

        :param term: The first search term. A text or a selector.
        :type term: str
        :param scrap_type: The type of webscraping. - **Default:** enum.ScrapType.TEXT
        :type scrap_type: enum.ScrapType.
        :param presence: If the element should exist or not in the screen. - **Default:** False
        :type presence: bool
        :param position: If the element should exist at a specific position. e.g. The fourth button. - **Default:** 0
        :type position: int
        :param optional_term: The second search term. A selector used in MIXED webscraping. - **Default:** None
        :type optional_term: str
        :param main_container: The selector of a container element that has all other elements. - **Default:** None
        :type main_container: str

        Usage:

        >>> # Calling the method:
        >>> self.wait_element(term=".ui-button.ui-dialog-titlebar-close[title='Close']", scrap_type=enum.ScrapType.CSS_SELECTOR)
        """

        self.twebview_context = twebview

        endtime = time.time() + self.config.time_out
        logger().debug(f"Waiting for element | term='{term}'")

        if presence:
            while (not self.element_exists(term, scrap_type, position, optional_term, main_container, check_error, twebview, second_term) and time.time() < endtime):
                time.sleep(0.1)
        else:
            while (self.element_exists(term, scrap_type, position, optional_term, main_container, check_error, twebview) and time.time() < endtime):
                time.sleep(0.1)

        if time.time() > endtime:
            if term == "[name='cGetUser']":
                self.close_resolution_screen()
            else:
                if self.webapp_shadowroot():
                    class_term = "wa-dialog"
                else:
                    class_term = ".ui-button.ui-dialog-titlebar-close[title='Close']"
                if  class_term in term:
                    return False
                
                # Fallback: retry once without filtering blocked containers.
                self.filter_blocked_containers = False
                ele_without_filter = self.element_exists(term, scrap_type, position, optional_term, 
                                                          main_container, check_error, twebview, second_term)

                if (presence and ele_without_filter) or (not presence and not ele_without_filter):
                    logger().debug("Element found without blocked-container filtering.")
                else:
                    self.filter_blocked_containers = True
                    self.restart_counter += 1
                    logger().debug(f'wait_element doesn\'t found term: {term}')
                    if presence:
                        self.log_error(f"Element '{term}' not found!")
                    else:
                        self.log_error(f"Unexpected element '{term}' found!")

        presence_endtime = time.time() + 10
        if presence:

            logger().debug("Element found! Waiting for element to be displayed.")

            element = next(iter(self.web_scrap(term=term, scrap_type=scrap_type, optional_term=optional_term, main_container=main_container, check_error=check_error, twebview=twebview, second_term=second_term) or []), None)

            if element is not None:

                sel_element = lambda: self.soup_to_selenium(element) if type(element) == Tag else element
                if self.webapp_shadowroot():
                    self.scroll_to_element(sel_element())
                sel_element_isdisplayed = False

                while(not sel_element_isdisplayed and time.time() < presence_endtime):
                    try:
                        if sel_element != None:
                            sel_element_isdisplayed = sel_element().is_displayed()
                        else:
                            sel_element = lambda:self.soup_to_selenium(element)
                        time.sleep(0.1)
                    except AttributeError:
                        pass
                    except StaleElementReferenceException:
                        pass
                    
        self.filter_blocked_containers = True


    def wait_element_timeout(self, term, scrap_type=enum.ScrapType.TEXT, timeout=5.0, step=0.1, presence=True, position=0, optional_term=None, main_container=".tmodaldialog,.ui-dialog, wa-dialog, body", check_error=True, twebview=False):
        """
        [Internal]

        Waits until the desired element is located on the screen or until the timeout is met.

        :param term: The first search term. A text or a selector.
        :type term: str
        :param scrap_type: The type of webscraping. - **Default:** enum.ScrapType.TEXT
        :type scrap_type: enum.ScrapType.
        :param timeout: The maximum amount of time of wait. - **Default:** 5.0
        :type timeout: float
        :param timeout: The amount of time each step should wait. - **Default:** 0.1
        :type timeout: float
        :param presence: If the element should exist or not in the screen. - **Default:** False
        :type presence: bool
        :param position: If the element should exist at a specific position. e.g. The fourth button. - **Default:** 0
        :type position: int
        :param optional_term: The second search term. A selector used in MIXED webscraping. - **Default:** None
        :type optional_term: str
        :param main_container: The selector of a container element that has all other elements. - **Default:** None
        :type main_container: str

        Usage:

        >>> # Calling the method:
        >>> self.wait_element_timeout(term=button, scrap_type=enum.ScrapType.MIXED, optional_term="button", timeout=10, step=0.1)
        """
        self.twebview_context = twebview

        element = None
        success = False
        if presence:
            endtime = time.time() + timeout
            while time.time() < endtime:
                time.sleep(step)
                if self.element_exists(term, scrap_type, position, optional_term, main_container, check_error, twebview):
                    success = True
                    break
        else:
            endtime = time.time() + timeout
            while time.time() < endtime:
                time.sleep(step)
                if not self.element_exists(term, scrap_type, position, optional_term, main_container, check_error):
                    success = True
                    break

        if presence and success:
            if self.config.debug_log:
                logger().debug("Element found! Waiting for element to be displayed.")

            element = self.web_scrap(term=term, scrap_type=scrap_type, optional_term=optional_term, main_container=main_container, check_error=check_error, twebview=twebview, position=position)

            if element:
                element = next(iter(element), None)
                if type(element) == Tag:
                    sel_element = lambda: self.driver.find_element(By.XPATH, xpath_soup(element))


                while(time.time() < endtime and not self.element_is_displayed(element)):
                    try:
                        time.sleep(0.1)

                        if self.config.poui_login:
                            self.switch_to_iframe()

                        self.scroll_to_element(sel_element())
                        if(sel_element().is_displayed()):
                            break
                    except:
                        continue
        return success


    def get_selected_row(self, rows):
        """
        [Internal]

        From a list of rows, filter the selected one.

        :param rows: List of rows.
        :type rows: List of Beautiful Soup objects

        :return: The selected row.
        :rtype: Beautiful Soup object.

        Usage:

        >>> # Calling the method:
        >>> selected_row = self.get_selected_row(rows)
        """

        filtered_rows = list(filter(lambda x: self.driver.execute_script("return arguments[0].querySelector('td.selected-cell')", x),rows))
        if filtered_rows:
            return next(iter(filtered_rows), None)

        filtered_rows =list(filter(lambda x: self.driver.execute_script("return arguments[0].querySelector('.selected-row')", x),rows))
        if filtered_rows:
            return next(iter(filtered_rows), None)

        return next(reversed(rows), None)


    def SetFilePath(self, value, button = ""):
        """
        Fills the path screen with the desired path

        .. warning::
            Necessary informed the button name or the program will select the current button name.

        :param value: Path to be inputted.
        :type value: str
        :param button: Name button from path screen.
        :type button: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetFilePath(r"C:\\folder")
        >>> oHelper.SetFilePath(r"C:\\folder","save")
        """
        if self.webapp_shadowroot():
            self.wait_element(self.language.file_name, enum.ScrapType.MIXED, optional_term='wa-file-picker')
            soup = self.get_current_DOM()
            containers_soup = next(iter(soup.select('wa-file-picker')), None)
            element = self.driver.execute_script(f"return arguments[0].shadowRoot.getElementById('txtPath')", self.soup_to_selenium(containers_soup))
            if element:
                self.driver.execute_script("document.querySelector('wa-file-picker').shadowRoot.querySelector('#{}').value='';".format(element.get_attribute("id")))

                self.send_keys(element, self.replace_slash(value))
                elements = self.execute_js_selector('button, wa-button', self.soup_to_selenium(containers_soup))
                possible_buttons = button.upper() + '_' + self.language.open.upper() + '_' + self.language.save.upper()
                if elements:
                    elements = list(filter(lambda x: x.text.strip().upper() in possible_buttons, elements))
        else:
            self.wait_element(self.language.file_name)
            element = self.driver.find_element(By.CSS_SELECTOR, ".filepath input")

            if element:
                self.driver.execute_script("document.querySelector('#{}').value='';".format(element.get_attribute("id")))
                self.send_keys(element, self.replace_slash(value))
                elements = self.driver.find_elements(By.CSS_SELECTOR, ".tremoteopensave button")

        if elements:
            for line in elements:
                if button != "":
                    if line.text.strip().upper() == button.upper():
                        self.click(line)
                        break
                if line.text.strip().upper() == self.language.open.upper():
                    self.click(line)
                    break
                if line.text.strip().upper() == self.language.save.upper():
                    self.click(line)
                    break

                self.log_error(f"Button: {button} not found")

    def MessageBoxClick(self, button_text):
        """
        Clicks on desired button inside a Messagebox element.

        :param button_text: Desired button to click.
        :type button_text: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.MessageBoxClick("Ok")
        """
        regx_sub = r"[\n?\s?]"
        if self.webapp_shadowroot():
            box_term = "wa-message-box"
            self.wait_element(term=box_term, main_container='body', scrap_type = enum.ScrapType.CSS_SELECTOR)
        else:
            box_term = ".messagebox-container"
            self.wait_element(box_term, enum.ScrapType.CSS_SELECTOR)

        content = self.driver.page_source
        soup = BeautifulSoup(content,"html.parser")
        container = soup.select(box_term)
        if container:
            buttons = self.execute_js_selector('wa-button', self.soup_to_selenium(container[0])) if self.webapp_shadowroot() else container[0].select(".ui-button")
            button = list(filter(lambda x: re.sub(regx_sub,'', x.text).lower() == button_text.lower(), buttons))
            if button:
                selenium_button = button[0] if self.webapp_shadowroot() else self.driver.find_element(By.XPATH, xpath_soup(button[0]))
                self.send_action(action=self.click, element=lambda: selenium_button)


    def get_enchoice_button_ids(self, layer):
        """
        [Internal]

        If current layer level has an enchoice, returns all buttons' ids.

        :param layer: Current layer level that the application is.
        :type layer: int

        :return: List with enchoice's buttons' ids.
        :rtype: List of str

        Usage:

        >>> # Calling the method:
        >>> self.get_enchoice_button_ids(current_layer)
        """
        try:
            soup = self.get_current_DOM()
            current_layer = self.zindex_sort(soup.select(".tmodaldialog"), False)[layer - 1]
            buttons = list(filter(lambda x: x.text.strip() != "", current_layer.select(".tpanel button")))
            return list(map(lambda x: x.parent.attrs["id"], buttons))
        except Exception as error:
            return []

    def CheckView(self, text, element_type="help"):
        """
        Checks if a certain text is present in the screen at the time and takes an action.

        "help" - alerts with messages of errors.

        :param text: Text to be checked.
        :type text: str
        :param element_type: Type of element. - **Default:** "help"
        :type element_type: str

        Usage:

        >>> # Calling the method.
        >>> oHelper.CheckView("Processing")
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field that is on the second grid of the screen:
        >>> oHelper.CheckView("Text",element_type=text-view)
        >>> #-----------------------------------------
        """

        entrypoint_function = self.utils.get_main_entrypoint_from_stack()
        entrypoint_prefix = f"[{entrypoint_function}] " if entrypoint_function and entrypoint_function != "function_name" else ""

        if element_type == "help":
            logger().info(f"Checking text on screen: {text}")
            if self.webapp_shadowroot():
                term = '.dict-tsay'
            else:
                term = '.tsay'

            self.wait_element_timeout(term=text, scrap_type=enum.ScrapType.MIXED, timeout=2.5, step=0.5, optional_term=term, check_error=False)
            if self.webapp_shadowroot():
                if not self.element_exists(term=text, scrap_type=enum.ScrapType.MIXED, optional_term=term, main_container="wa-text-view", check_error=False):
                    self.errors.append(f"{entrypoint_prefix}{self.language.messages.text_not_found}({text})")
            else:
                if not self.element_exists(term=text, scrap_type=enum.ScrapType.MIXED, optional_term=".tsay", check_error=False):
                    self.errors.append(f"{entrypoint_prefix}{self.language.messages.text_not_found}({text})")

        if element_type == "message-box":
            logger().info(f"Checking text on screen: {text}")

            term = 'wa-message-box, wa-dialog'

            self.wait_element_timeout(term=text, scrap_type=enum.ScrapType.TEXT, timeout=2.5, step=0.5, optional_term=term, check_error=False)
            if not self.element_exists(term=text, scrap_type=enum.ScrapType.TEXT, main_container=term, check_error=False):
                self.errors.append(f"{entrypoint_prefix}{self.language.messages.text_not_found}({text})")

        if element_type == "text-view":
            logger().info(f"Checking text on screen: {text}")

            term = 'wa-text-view'

            self.wait_element_timeout(term=text, scrap_type=enum.ScrapType.TEXT, timeout=2.5, step=0.5, optional_term=term, check_error=False)
            if not self.element_exists(term=text, scrap_type=enum.ScrapType.TEXT, main_container=term, check_error=False):
                self.errors.append(f"{entrypoint_prefix}{self.language.messages.text_not_found}({text})")


    def try_send_keys(self, element_function, key, try_counter=1):
        """
        [Internal]

        Tries to send value to element using different techniques.
        Meant to be used inside of a loop.

        :param element_function: The function that returns the element that would receive the value.
        :type element_function: function object
        :param key: The value that would be sent to the element.
        :type key: str or selenium.webdriver.common.keys
        :param try_counter: This counter will decide which technique should be used. - **Default:** 0
        :type try_counter: int

        Usage:

        >>> # Calling the method:
        >>> self.try_send_keys(selenium_input, user_value, try_counter)
        """

        action_send_keys = None
        is_active_element  = lambda : self.is_active_element(element_function())

        logger().debug(f"Trying to send keys to element using technique {try_counter}")
        self.wait_until_to( expected_condition = "visibility_of", element = element_function )

        if try_counter == 1:
            element_function().send_keys(Keys.HOME)
            ActionChains(self.driver).key_down(Keys.SHIFT).send_keys(Keys.END).key_up(Keys.SHIFT).perform()
            if is_active_element():
                element_function().send_keys(key)
        elif try_counter == 2:
            ActionChains(self.driver).send_keys(Keys.HOME).perform()
            ActionChains(self.driver).key_down(Keys.SHIFT).send_keys(Keys.END).key_up(Keys.SHIFT).perform()
            action_send_keys = ActionChains(self.driver).move_to_element(element_function()).send_keys(key)
        elif try_counter == 3:
            element_function().send_keys(Keys.HOME)
            ActionChains(self.driver).key_down(Keys.SHIFT).send_keys(Keys.DOWN).key_up(Keys.SHIFT).perform()
            action_send_keys = ActionChains(self.driver).move_to_element(element_function()).send_keys(key)
        else:
            element_function().send_keys(Keys.HOME)
            ActionChains(self.driver).key_down(Keys.SHIFT).send_keys(Keys.END).key_up(Keys.SHIFT).perform()
            action_send_keys = ActionChains(self.driver).move_to_element(element_function()).send_keys(key)

        if action_send_keys and is_active_element():
            action_send_keys.perform()

    def is_active_element(self, element):
        """
        [Internal]

        Return true if an element is active status

        :param element: Element to analyse
        :type element: Selenium object

        :return: A list containing a BeautifulSoup object next to the label
        :rtype: List of BeautifulSoup objects
        """

        is_active = self.switch_to_active_element() == element

        if is_active:
            return is_active
        else :
            shadow_input = self.execute_js_selector('input, textarea', self.switch_to_active_element(), get_all=False)
            return shadow_input == element



    def find_label_element(self, label_text, container= None, position = 1, input_field=True, direction=None):
        """
        [Internal]

        Find input element next to label containing the label_text parameter.

        :param label_text: The label text to be searched
        :type label_text: str
        :param container: The main container object to be used
        :type container: BeautifulSoup object

        :return: A list containing a BeautifulSoup object next to the label
        :rtype: List of BeautifulSoup objects

        Usage:

        >>> self.find_label_element("User:", container_object)
        """
        try:
            if container:
                elements = self.filter_label_element(label_text, container, position)
            if elements:
                for element in elements:
                    elem = self.search_element_position(label_text, position, input_field, direction)
                    if elem:
                        return elem

                    #Checking previous and next element:
                    next_sibling = element.find_next_sibling("div")
                    second_next_sibling = next_sibling.find_next_sibling("div")

                    previous_sibling = element.find_next_sibling("div")
                    second_previous_sibling = previous_sibling.find_next_sibling("div")

                    #If current element is tsay and next or second next element is tget or tcombobox => return tget or tcombobox
                    if (hasattr(element, "attrs") and "class" in element.attrs
                        and "tsay" in element.attrs["class"]
                        and (hasattr(next_sibling, "attrs") and "class" in next_sibling.attrs and "id" in next_sibling.attrs
                        and ("tget" in next_sibling.attrs["class"] or "tcombobox" in next_sibling.attrs["class"])
                        and next_sibling.attrs["id"] not in self.used_ids)
                        or (hasattr(second_next_sibling, "attrs") and "class" in second_next_sibling.attrs and "id" in second_next_sibling.attrs
                        and ("tget" in second_next_sibling.attrs["class"] or "tcombobox" in second_next_sibling.attrs["class"])
                        and second_next_sibling.attrs["id"] not in self.used_ids)):

                        if (("tget" in next_sibling.attrs["class"]
                                or "tcombobox" in next_sibling.attrs["class"])
                                and next_sibling.attrs["id"] not in self.used_ids):
                            self.used_ids[next_sibling.attrs["id"]] = container.attrs["id"]
                            return [next_sibling]
                        elif (("tget" in second_next_sibling.attrs["class"]
                                or "tcombobox" in second_next_sibling.attrs["class"])
                                and second_next_sibling.attrs["id"] not in self.used_ids):
                            self.used_ids[second_next_sibling.attrs["id"]] = container.attrs["id"]
                            return [second_next_sibling]
                        else:
                            return[]

                    #If current element is tsay and previous or second previous element is tget or tcombobox => return tget or tcombobox
                    elif (hasattr(element, "attrs") and "class" in element.attrs
                        and "tsay" in element.attrs["class"]
                        and (hasattr(previous_sibling, "attrs") and "class" in previous_sibling.attrs and "id" in previous_sibling.attrs
                        and ("tget" in previous_sibling.attrs["class"] or "tcombobox" in previous_sibling.attrs["class"])
                        and previous_sibling.attrs["id"] not in self.used_ids)
                        or (hasattr(second_previous_sibling, "attrs") and "class" in second_previous_sibling.attrs and "id" in second_previous_sibling.attrs
                        and ("tget" in second_previous_sibling.attrs["class"] or "tcombobox" in second_previous_sibling.attrs["class"])
                        and second_previous_sibling.attrs["id"] not in self.used_ids)):

                        if (("tget" in previous_sibling.attrs["class"]
                                or "tcombobox" in previous_sibling.attrs["class"])
                                and previous_sibling.attrs["id"] not in self.used_ids):
                            self.used_ids[previous_sibling.attrs["id"]] = container.attrs["id"]
                            return [previous_sibling]
                        elif (("tget" in second_previous_sibling.attrs["class"]
                                or "tcombobox" in second_previous_sibling.attrs["class"])
                                and second_previous_sibling.attrs["id"] not in self.used_ids):
                            self.used_ids[second_previous_sibling.attrs["id"]] = container.attrs["id"]
                            return [second_previous_sibling]
                        else:
                            return []

                    #If element is not tsay => return it
                    elif (hasattr(element, "attrs") and "class" in element.attrs
                        and "tsay" not in element.attrs["class"]):
                        return self.search_element_position(label_text)

                #If label exists but there is no element associated with it => return empty list
                if not element:
                    return []
                else:
                    return self.search_element_position(label_text)
            else:
                return []
        except AttributeError:
            return self.search_element_position(label_text)

    def log_error(self, message, new_log_line=True, skip_restart=False):
        """
        [Internal]

        Finishes execution of test case with an error and creates the log information for that test.

        :param message: Message to be logged
        :type message: str
        :param new_log_line: Boolean value if Message should be logged as new line or not. - **Default:** True
        :type new_log_line: bool

        Usage:

        >>> #Calling the method:
        >>> self.log_error("Element was not found")
        """

        self.filter_blocked_containers = True

        if self.blocker:
            message += f' Blocker: {self.blocker}'
            self.blocker = None

        if self.config.smart_test:
            self.log.log_exec_file()

        self.clear_grid()
        logger().warning(f"Warning log_error {message}")

        if self.config.smart_test or self.config.debug_log:
            logger().debug(f"***System Info*** in log_error():")
            system_info()

        stack_item = self.log.get_testcase_stack()
        entrypoint_function = self.utils.get_main_entrypoint_from_stack()
        entrypoint_prefix = f"[{entrypoint_function}] " if entrypoint_function and entrypoint_function != "function_name" else ""
        test_number = f"{stack_item.split('_')[-1]} - " if stack_item else ""
        log_message = f"{test_number}{entrypoint_prefix}{message}"
        self.message = log_message
        self.expected = False
        self.log.seconds = self.log.set_seconds(self.log.initial_time)
        self.log.initial_time = datetime.today()
        self.log.testcase_seconds = self.log.set_seconds(self.log.testcase_initial_time)
        self.log.ct_method, self.log.ct_number = self.log.ident_test()

        if self.config.new_log:
            self.execution_flow()

        proceed_action = lambda: ((stack_item != "setUpClass") or (stack_item == "setUpClass" and self.restart_counter == 3))

        if self.config.screenshot and proceed_action() and stack_item not in self.log.test_case_log and self.driver:
            self.log.take_screenshot_log(self.driver, stack_item, test_number)
            time.sleep(1)

        if new_log_line and proceed_action():
            self.log.new_line(False, log_message)
        if proceed_action() and self.log.has_csv_condition():
            self.log.generate_log()
        self.errors = []
        if not self.config.skip_restart and len(self.log.list_of_testcases()) >= 1 and self.config.initial_program != '':
            self.restart()
        elif self.config.coverage and self.config.initial_program != '':
            self.restart()
        else:
            try:
                if self.driver:
                    self.driver.close()
            except Exception as e:
                logger().exception(f"Warning Log Error Close {str(e)}")

        if self.restart_counter > 2:

            if self.config.num_exec and stack_item == "setUpClass" or stack_item == "tearDownClass" and self.log.checks_empty_line():
                if not self.num_exec.post_exec(self.config.url_set_end_exec, 'ErrorSetFimExec'):
                    self.restart_counter = 3
                    self.log_error(f"WARNING: Couldn't possible send num_exec to server please check log.")

                if self.config.check_dump:
                    self.check_dmp_file()

            if (stack_item == "setUpClass") :
                try:
                    if self.driver:
                        self.driver.close()
                except Exception as e:
                    logger().exception(f"Warning Log Error Close {str(e)}")

        if stack_item != "setUpClass":
            self.restart_counter = 0

        if proceed_action() or not self.check_release_newlog():
            self.config._program_set_by_restart = False
            self.config._lateral_menu_set_by_restart = False
            if self.restart_counter >= 3:
                self.restart_counter = 0
            self.assertTrue(False, log_message)

    def ClickIcon(self, icon_text, position=1):
        """
        Clicks on an Icon button based on its tooltip text or Alt attribute title.

        :param icon_text: The tooltip/title text.
        :type icon_text: str
        :param position: Position which element is located. - **Default:** 1
        :type position: int

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickIcon("Add")
        >>> oHelper.ClickIcon("Edit")
        """
        icon = ""
        success = False
        filtered_buttons = None
        position -= 1

        endtime = time.time() + self.config.time_out
        while(time.time() < endtime and not icon and not success):
            if self.webapp_shadowroot():
                selector = "wa-toolbar, .dict-tbtnbmp2, .dict-tbtnbmp"
            else:
                selector = ".ttoolbar, .tbtnbmp"

            self.wait_element(term=selector, scrap_type=enum.ScrapType.CSS_SELECTOR)
            soup = self.get_current_DOM()
            if self.webapp_shadowroot():
                container = next(iter(self.zindex_sort(soup.select("wa-dialog"))), None)
            else:
                container = next(iter(self.zindex_sort(soup.select(".tmodaldialog"))), None)
            container = container if container else soup
            if self.webapp_shadowroot():
                tbtnbmp_img = self.on_screen_enabled(container.select(selector))
            else:
                tbtnbmp_img = self.on_screen_enabled(container.select(".tbtnbmp > img"))
            tbtnbmp_img_str = " ".join(str(x) for x in tbtnbmp_img) if tbtnbmp_img else ''

            if icon_text not in tbtnbmp_img_str:
                container = self.get_current_container()
                if self.webapp_shadowroot():
                    tbtnbmp_img = self.on_screen_enabled(container.select("wa-toolbar,.dict-tbtnbmp2"))
                else:
                    tbtnbmp_img = self.on_screen_enabled(container.select(".tbtnbmp > img"))

            if tbtnbmp_img and len(tbtnbmp_img) -1 >= position:
                if self.webapp_shadowroot():
                    icon = list(filter(lambda x: icon_text == x.get("title"), tbtnbmp_img))
                    if icon and isinstance(icon, list):
                        icon = list(filter(lambda x: icon_text == x.get("title"), tbtnbmp_img))[position]
                else:
                    icon = list(filter(lambda x: icon_text == self.soup_to_selenium(x).get_attribute("alt"), tbtnbmp_img))[position]

            if not icon:

                if self.webapp_shadowroot():
                    buttons = self.on_screen_enabled(container.select('wa-button'))
                else:
                    buttons = self.on_screen_enabled(container.select("button[style]"))

                logger().info("Searching for Icon")
                if buttons:
                    filtered_buttons = list(filter(lambda x: "title" in x.attrs and icon_text.lower().strip() in x['title'].lower().strip(), buttons))
                    if not filtered_buttons:
                        filtered_buttons = self.filter_by_tooltip_value(buttons, icon_text)
                    if filtered_buttons and len(filtered_buttons) -1 >= position:
                        icon = next(iter(filtered_buttons), None)

            if icon:
                element = lambda: self.soup_to_selenium(icon)
                self.set_element_focus(element())
                success = self.click(element())

        if not icon:
            self.log_error(f"Couldn't find Icon: {icon_text}.")
        if not success:
            self.log_error(f"Couldn't click Icon: {icon_text}.")

    def AddParameter(self, parameter, branch, portuguese_value, english_value="", spanish_value=""):
        """
        Adds a parameter to the queue of parameters to be set by SetParameters method.

        :param parameter: The parameter name.
        :type parameter: str
        :param branch: The branch to be filled in parameter edit screen.
        :type branch: str
        :param portuguese_value: The value for a portuguese repository.
        :type portuguese_value: str
        :param english_value: The value for an english repository.
        :type english_value: str
        :param spanish_value: The value for a spanish repository.
        :type spanish_value: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.AddParameter("MV_MVCSA1", "", ".F.", ".F.", ".F.")
        """

        logger().info(f"AddParameter: {parameter}")

        self.parameter_added = True

        if 'POUILogin' in self.config.json_data and self.config.json_data['POUILogin'] == True:
            twebview = True
        else:
            twebview = False

        if(self.config.smart_test or self.config.parameter_url):

            if self.tmenu_screen is None:
                self.tmenu_screen = self.check_tmenu_screen()
                logger().debug(f"Menu on screen: {self.tmenu_screen}")

            value = self.parameter_url_value( self.config.language.lower(),
                {'pt-br': portuguese_value, 'en-us': english_value, 'es-es': spanish_value})

            logger().debug(f"Adding parameter url...")

            self.driver_get(
                url=f"""{self.config.url}/?StartProg=u_AddParameter&a={parameter}&a={
                    branch}&a={value}&Env={self.config.environment}"""
            )

            logger().debug(f"Parameter Url added")

            endtime = time.time() + self.config.time_out
            halftime = time.time() + 30

            while (time.time() < endtime and not self.element_exists(term="[name='cGetUser'] > input, [name='cGetUser'], [name='login']",
                                    scrap_type=enum.ScrapType.CSS_SELECTOR, main_container='body', twebview=twebview)):

                logger().info(f"Start while timeout: {parameter}")
                tmessagebox = self.web_scrap(".tmessagebox", scrap_type=enum.ScrapType.CSS_SELECTOR,
                    optional_term=None, label=False, main_container="body")
                if( tmessagebox ):
                    self.restart_counter = 3
                    self.log_error(f" AddParameter error: {tmessagebox[0].text}")

                if ( not tmessagebox and time.time() >= halftime):
                    halftime = time.time() + 30
                    logger().info(f"Enter if tmessagebox: {parameter}")
                    self.driver_get(url=f"""{self.config.url}/?StartProg=u_AddParameter&a={parameter}&a={
                        branch}&a={value}&Env={self.config.environment}""")
        else:
            self.parameters.append([parameter.strip(), branch, portuguese_value, english_value, spanish_value])


    def SetParameters(self):
        """
        Sets the parameters in CFG screen. The parameters must be passed with calls for **AddParameter** method.

        Usage:

        >>> # Adding Parameter:
        >>> oHelper.AddParameter("MV_MVCSA1", "", ".F.", ".F.", ".F.")
        >>> # Calling the method:
        >>> oHelper.SetParameters()
        """

        if not self.parameter_added:
            logger().warning("SetParameters called without any AddParameter. "
                             "Parameters must be added with AddParameter before SetParameters.")
            return

        try:
            if(self.config.smart_test or self.config.parameter_url):
                self.parameter_url(restore_backup=False)
            else:
                self.parameter_screen(restore_backup=False)
            self.parameters_set = True
        finally:
            self.parameter_added = False

    def RestoreParameters(self):
        """
        Restores parameters to previous value in CFG screen. Should be used after a **SetParameters** call.

        Usage:

        >>> # Adding Parameter:
        >>> oHelper.AddParameter("MV_MVCSA1", "", ".F.", ".F.", ".F.")
        >>> # Calling the method:
        >>> oHelper.SetParameters()
        """
        if not self.parameters_set:
            logger().warning("RestoreParameters called without a previous AddParameter + SetParameters. "
                             "Nothing to restore.")
            return

        try:
            if(self.config.smart_test or self.config.parameter_url):
                self.tmenu_screen = self.check_tmenu_screen()
                self.parameter_url(restore_backup=True)
            else:
                self.parameter_screen(restore_backup=True)
        finally:
            self.parameters_set = False

    def parameter_url(self, restore_backup=False):
        """
        [Internal]

        Internal method of set and restore parameters.

        :param restore_backup: Boolean if method should restore the parameters.
        :type restore_backup: bool

        Usage:

        >>> # Calling the method:
        >>> self.parameter_url(restore_backup=False)
        """
        try_counter = False

        if 'POUILogin' in self.config.json_data and self.config.json_data['POUILogin'] == True:
            twebview = True
        else:
            twebview = False

        endtime = time.time() + self.config.time_out
        halftime = ((endtime - time.time()) / 2)
        function_to_call = "u_SetParam" if restore_backup is False else "u_RestorePar"
        if restore_backup == True and self.parameters:
            return

        time.sleep(3)
        self.driver_get(url=f"""{self.config.url}/?StartProg={function_to_call}&a={self.config.group}&a={
                self.config.branch}&a={self.config.user}&a={self.config.password}&Env={self.config.environment}""")

        while ( time.time() < endtime and not self.wait_element_timeout(term="[name='cGetUser'] > input, [name='cGetUser'], [name='login']", timeout = 1,
            scrap_type=enum.ScrapType.CSS_SELECTOR, main_container='body', twebview=twebview)):

            logger().info("Start while timeout: parameter_url")
            tmessagebox = self.web_scrap(".tmessagebox", scrap_type=enum.ScrapType.CSS_SELECTOR,
                optional_term=None, label=False, main_container="body")
            if( tmessagebox ):
                method = "SetParameters" if restore_backup is False else "RestoreParameters"
                self.restart_counter = 3
                self.log_error(f" {method} error: {tmessagebox[0].text}")

            if ( not tmessagebox and ((endtime) - time.time() < halftime) and not try_counter):
                logger().info(f"parameter_url: {function_to_call} again")
                self.driver_get(url=f"""{self.config.url}/?StartProg={function_to_call}&a={self.config.group}&a={
                        self.config.branch}&a={self.config.user}&a={self.config.password}&Env={self.config.environment}""")
                try_counter = True


        time.sleep(3)
        logger().info(f"Finish parameter_url while")
        self.driver_get(url=self.config.url)
        self.Setup(self.config.initial_program, self.config.date, self.config.group,
            self.config.branch, self.config.module, save_input=not self.config.autostart)


        if not self.tmenu_screen:
            logger().debug(f"Re-open menu on screen: {self.tmenu_screen}")
            from tir.technologies.core.events import emit
            if ">" in self.config.routine:
                emit('route.set_lateral_menu', self.config.routine, save_input=False)
            else:
                emit('route.program', self.config.routine, self.config.routine_module)

        self.tmenu_screen = None

    def parameter_screen(self, restore_backup):
        """
        [Internal]

        Internal method of SetParameters and RestoreParameters.

        :param restore_backup: Boolean if method should restore the parameters.
        :type restore_backup: bool

        Usage:

        >>> # Calling the method:
        >>> self.parameter_screen(restore_backup=False)
        """
        label_param = None
        exception = None
        stack = None
        img_param = []

        self.tmenu_screen = self.check_tmenu_screen()

        try:
            self.driver_refresh()
        except Exception as error:
            exception = error

        if not exception:
            if self.config.browser.lower() == "chrome":
                try:
                    self.wait_until_to( expected_condition = "alert_is_present" )
                    self.driver.switch_to_alert().accept()
                except:
                    pass

            self.Setup("SIGACFG", self.config.date, self.config.group, self.config.branch, self.config.module, save_input=False)
            from tir.technologies.core.events import emit
            emit('route.set_lateral_menu', self.config.parameter_menu if self.config.parameter_menu else self.language.parameter_menu, save_input=False,
                 program_name='CFGX017')

            self.wait_element(term=".ttoolbar, wa-toolbar, wa-panel", scrap_type=enum.ScrapType.CSS_SELECTOR)
            self.wait_element_timeout(term="img[src*=bmpserv1]", scrap_type=enum.ScrapType.CSS_SELECTOR, timeout=5.0, step=0.5)

            endtime = time.time() + self.config.time_out

            while(time.time() < endtime and not label_param):

                container = self.get_current_container()
                if self.webapp_shadowroot():
                    bs_tree = container.select('wa-tree')
                    if bs_tree:
                        shadow_tree_node = self.execute_js_selector('wa-tree-node',
                                                                    self.soup_to_selenium(next(iter(bs_tree))))
                        if shadow_tree_node:
                            label_serv1 = next(iter(shadow_tree_node), None)
                else:
                    img_serv1 = next(iter(container.select("img[src*='bmpserv1']")), None )
                    label_serv1 = next(iter(img_serv1.parent.select('label')), None)

                if label_serv1:
                    self.ClickTree(label_serv1.text.strip(), try_double_click=True)
                    self.wait_element_timeout(term="img[src*=bmpparam]", scrap_type=enum.ScrapType.CSS_SELECTOR, timeout=5.0, step=0.5)
                    container = self.get_current_container()

                    if self.webapp_shadowroot():
                        bs_tree_2 = container.select('wa-tree')
                        if bs_tree_2:
                            tree_nodes = self.execute_js_selector('wa-tree-node', self.soup_to_selenium(next(iter(bs_tree_2))))
                            if len(tree_nodes) > 1 :
                                img_param = tree_nodes[1]
                    else:
                        img_param = next(iter(container.select("img[src*='bmpparam']")), None )

                    if img_param:
                        label_param = img_param if self.webapp_shadowroot() else next(iter(img_param.parent.select('label')), None)

                        self.ClickTree(label_param.text.strip(), try_double_click=True)

            if not label_param:
                self.log_error(f"Couldn't find Icon")

            self.ClickIcon(self.language.search)

            self.fill_parameters(restore_backup=restore_backup)
            self.parameters = []
            self.ClickIcon(self.language.exit)
            time.sleep(1)

            if self.config.coverage:
                self.driver_refresh()
            else:
                self.Finish()

            self.Setup(self.config.initial_program, self.config.date, self.config.group, self.config.branch, self.config.module, save_input=not self.config.autostart)

            if not self.tmenu_screen:
                from tir.technologies.core.events import emit
                if ">" in self.config.routine:
                    emit('route.set_lateral_menu', self.config.routine, save_input=False)
                else:
                    emit('route.program', self.config.routine, self.config.routine_module)
        else:
            stack = next(iter(list(map(lambda x: x.function, filter(lambda x: re.search('tearDownClass', x.function), inspect.stack())))), None)
            if(stack and not stack.lower()  == "teardownclass"):
                self.restart_counter += 1
                self.log_error(f"Wasn't possible execute parameter_screen() method Exception: {exception}")

    def check_tmenu_screen(self):
        """
        [Internal]
        """

        try:
            self.wait_blocker()
            twebview = True if self.config.new_home else False
            return self.element_is_displayed(
                next(iter(self.web_scrap(term=".tmenu, .dict-tmenu, [class*='card-wrapper']", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body", twebview=twebview)),
                     None))
        except:
            return False

    def parameter_url_value(self, language, values = {'pt-br': '', 'en-us': '','es-es': '' }):
        """
        [Internal]

        Internal method of AddParameters to filter the values.

        :param language: The language of config file.
        :type language: str
        :param values: The values organized by language.
        :type values: dict[str, str]

        Usage:

        >>> # Calling the method:
        >>> self.parameter_url_value(language = self.config.language.lower(), values = {'pt-br': portuguese_value })
        """
        value = values[language]

        if not value:
            for vl in values.values():
                if vl:
                    value = vl

        value = value.replace("=","/\\")
        value = value.replace("|","\\/")
        value = value.replace("+","[2B]")

        return value

    def fill_parameters(self, restore_backup):
        """
        [Internal]

        Internal method of fill_parameters.
        Searches and edits all parameters in the queue.

        :param restore_backup: Boolean if method should restore the parameters.
        :type restore_backup: bool

        Usage:

        >>> # Calling the method:
        >>> self.fill_parameters(restore_backup=False)
        """
        parameter_list = self.backup_parameters if restore_backup else self.parameters
        for parameter in parameter_list:
            self.SetValue(self.language.search_by, parameter[0])
            self.used_ids = []
            self.SetButton(self.language.search2)
            self.ClickIcon(self.language.edit)

            if not restore_backup:
                current_branch = self.GetValue("X6_FIL")
                current_pt_value = self.GetValue("X6_CONTEUD")
                current_en_value = self.GetValue("X6_CONTENG")
                current_spa_value = self.GetValue("X6_CONTSPA")

                self.backup_parameters.append([parameter[0], current_branch.strip(), current_pt_value.strip(), current_en_value.strip(), current_spa_value.strip()])

            self.SetValue("X6_FIL", parameter[1]) if parameter[1] else None
            self.SetValue("X6_CONTEUD", parameter[2]) if parameter[2] else None
            self.SetValue("X6_CONTENG", parameter[3]) if parameter[3] else None
            self.SetValue("X6_CONTSPA", parameter[4]) if parameter[4] else None

            self.SetButton(self.language.save)
            if self.WaitShow(self.language.warning, timeout=5, throw_error=False):
                self.SetButton(self.language.continue_string)

    def filter_by_tooltip_value(self, element_list, expected_text):
        """
        [Internal]

        Filters elements by finding the tooltip value that is shown when mouseover event
        is triggered.

        :param element_list: The list to be filtered
        :type element_list: Beautiful Soup object list
        :param expected_text: The expected tooltip text.
        :type expected_text: str

        :return: The filtered list of elements.
        :rtype: Beautiful Soup object list

        Usage:

        >>> # Calling the method:
        >>> filtered_elements = self.filter_by_tooltip_value(my_element_list, "Edit")
        """
        return list(filter(lambda x: self.check_element_tooltip(x, expected_text), element_list))

    def check_element_tooltip(self, element, expected_text, contains=False):
        """
        [Internal]

        Internal method of ClickIcon.

        Fires the MouseOver event of an element, checks tooltip text, fires the MouseOut event and
        returns a boolean whether the tooltip has the expected text value or not.

        :param element: The target element object.
        :type element: BeautifulSoup object
        :param expected_text: The text that is expected to exist in button's tooltip.
        :type expected_text: str

        :return: Boolean value whether element has tooltip text or not.
        :rtype: bool

        Usage:

        >>> # Call the method:
        >>> has_add_text = self.check_element_tooltip(button_object, "Add")
        """
        has_text = False
        expected_text = re.sub(' ', '', expected_text.lower())
        element_function = False

        if self.webapp_shadowroot():
            tooltip_term = 'wa-tooltip'
            if type(element) == Tag:
                element = self.soup_to_selenium(element)
            if self.execute_js_selector('button', element):
                element_function = lambda: next(iter(self.execute_js_selector('button', element)))
            elif element:
                element_function = lambda: element
            try:
                ActionChains(self.driver).move_to_element(element_function().find_element(By.TAG_NAME, "input")).perform()
            except:
                ActionChains(self.driver).move_to_element(element_function()).perform()
        else:
            tooltip_term = '.ttooltip'
            element_function = lambda: self.driver.find_element(By.XPATH, xpath_soup(element))
            self.driver.execute_script(f"$(arguments[0]).mouseover()", element_function())

        time.sleep(2)
        tooltips = self.driver.find_elements(By.CSS_SELECTOR, tooltip_term)
        if not tooltips:
            tooltips = self.get_current_DOM().select(tooltip_term)
        if tooltips:
            has_text = (len(list(filter(lambda x: expected_text in re.sub(' ', '', x.text.lower()), tooltips))) > 0 if contains else (tooltips[0].text.lower() == expected_text.lower()))
        if element_function:
            self.driver.execute_script(f"$(arguments[0]).mouseout()", element_function())
        return has_text

    def WaitFieldValue(self, field, expected_value):
        """
        Wait until field has expected value.
        Recommended for Trigger fields.

        :param field: The desired field.
        :type field: str
        :param expected_value: The expected value.
        :type expected_value: str

        Usage:

        >>> # Calling method:
        >>> self.WaitFieldValue("CN0_DESCRI", "MY DESCRIPTION")
        """
        logger().info(f"Waiting for field {field} value to be: {expected_value}")
        field = re.sub(r"(\:*)(\?*)", "", field).strip()
        self.wait_element(field)

        field_soup = self.get_field(field)

        if not field_soup:
            self.log_error(f"Couldn't find field {field}")

        field_element = lambda: self.driver.find_element(By.XPATH, xpath_soup(field_soup))

        success = False
        endtime = time.time() + 60

        while(time.time() < endtime and not success):
            if ((field_element().text.strip() == expected_value) or
                (field_element().get_attribute("value").strip() == expected_value)):
                success = True
            time.sleep(0.5)

    def assert_result(self, expected, script_message):
        """
        [Internal]

        Asserts the result based on the expected value.

        :param expected: Expected value
        :type expected: bool

        Usage :

        >>> #Calling the method:
        >>> self.assert_result(True)
        """
        assert_false = self.search_stack('AssertFalse')
        self.expected = expected
        log_message = f"{self.log.ident_test()[1]} - "
        self.log.seconds = self.log.set_seconds(self.log.initial_time)
        self.log.initial_time = datetime.today()

        if self.config.smart_test:
            self.log.log_exec_file()

        if self.grid_input or self.grid_check:
            self.log_error("Grid fields were queued for input/check but weren't added/checked. Verify the necessity of a LoadGrid() call.")

        if self.errors:

            if self.expected:
                for field_msg in self.errors:
                    log_message += (" " + field_msg)
            else:
                log_message = ""

            self.expected = not self.expected

        if not self.errors and script_message:
            entrypoint_function = self.utils.get_main_entrypoint_from_stack()
            entrypoint = f"[{entrypoint_function}] " if entrypoint_function and entrypoint_function != "function_name" else ""
            script_message = entrypoint + script_message

        if self.expected:
            self.message = "" if not self.errors else log_message
            self.log.new_line(True, self.message)
        elif script_message:
            self.message = f"{log_message}{script_message}"
            self.log.new_line(False, self.message)
        else:
            self.message = self.language.assert_false_message if assert_false and not self.errors else log_message
            self.log.new_line(False, self.message)

        if self.log.has_csv_condition():
            self.log.generate_log()

        self.errors = []

        logger().info(self.message) if self.message else None

        if self.expected:
            self.assertTrue(True, "Passed")
        else:
            self.assertTrue(False, self.message)

        self.message = ""


    def ClickCheckBox(self, label_box_name, position=1, double_click=False):
        """
        Clicks on a Label in box on the screen.

        :param label_box_name: The label box name
        :type label_box_name: str
        :param position: index label box on interface
        :type position: int
        :param double_click: True if a double click in element is necessary.
        :type double_click: bool

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickCheckBox("Search",1)
        """

        img = None
        success = False
        containers_term = self.containers_selectors["AllContainers"]
        layers_before_click = self.check_layers(containers_term)

        logger().info(f"ClickCheckBox - Clicking on {label_box_name}")
        if position > 0:

            self.wait_element(label_box_name)

            endtime = time.time() + self.config.time_out
            while time.time() < endtime and not success:
                label_box = self.get_checkbox_label(label_box_name, position)
                if label_box:
                    checked_status = lambda: self.get_checkbox_status(label_box_name, position)
                    if 'tcheckbox' or 'dict-tcheckbox' in label_box.get_attribute_list('class'):
                        label_box_element =  lambda: self.execute_js_selector('input', self.soup_to_selenium(label_box),
                                                                              get_all=False)
                        check_before_click = checked_status()
                        click_action = self.double_click if double_click else self.click

                        success = self.send_action(action=click_action, element=label_box_element)
                        layers_after_click = self.check_layers(containers_term)
                        # If clicked opened a new screen assign success
                        if layers_after_click > layers_before_click:
                            success = True
                            break

                        # If not double click, check if the status changed
                        if not double_click:
                            check_after_click = checked_status()
                            success = check_after_click != check_before_click

                    if not success:
                        label_box = label_box.parent
                        if label_box.find_next('img'):
                            if hasattr(label_box.find_next('img'), 'src'):
                                img = label_box.find_next('img').attrs['src'].split('/')[-1] if \
                                label_box.find_next('img').attrs['src'] else None

                        if 'tcheckbox' in label_box.get_attribute_list('class') or img == 'lbno_mdi.png':
                            label_box_element = lambda: self.soup_to_selenium(label_box)
                            self.wait_until_to(expected_condition="element_to_be_clickable", element=label_box,
                                            locator=By.XPATH)
                            if double_click:
                                success = self.send_action(action=self.double_click , element=label_box_element)
                            else:
                                success = self.send_action(action=self.click, element=label_box_element)

            if not success:
                self.log_error("Checkbox index is invalid.")


    def get_checkbox_status(self, label_box_name, position=1):
        """
        Get the status of a checkbox
        (checked or not checked)

        :param label_box_name:
        :param position:
        :return: Boolean
        :rtype: bool
        """
        checkbox_label = self.get_checkbox_label(label_box_name, position)
        try:
            if hasattr(checkbox_label, 'attrs') and 'checked' in checkbox_label.attrs:
                return True
            selenium_elem = self.soup_to_selenium(checkbox_label)
            return bool(selenium_elem.get_attribute('checked'))
        except Exception:
            return False


    def get_checkbox_label(self, label_box_name, position):
        '''Get checkbox from label name

        :param label_box_name: String
        :param position: int
        :return: BS object
        '''
        label_box = None
        container = self.get_current_container()
        if not container:
            logger().debug("Couldn't locate box container.")
            return

        filtered_labels_boxs = self.filter_label_element(label_box_name, container, position,
                             twebview=False, label_selector="span, wa-checkbox")

        if not filtered_labels_boxs:
            filtered_labels_boxs = self.search_element_position(label_box_name, position, input_field=True,
                                                                direction=None, input_selector='wa-checkbox')
            label_box = filtered_labels_boxs

        if filtered_labels_boxs:
            label_box = filtered_labels_boxs[0].parent if not self.webapp_shadowroot() else filtered_labels_boxs[0]

        return label_box

    def ClickLabel(self, label_name, position=0):
        """
        Clicks on a Label on the screen.

        :param label_name: The label name
        :type label_name: str

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickLabel("Search")
        """
        logger().info(f"Clicking on {label_name}")

        bs_label = ''
        label = ''
        filtered_labels = []
        try_containers_blocked = False

        self.wait_blocker()
        self.wait_element(label_name)
        
        endtime = time.time() + self.config.time_out
        while(not label):

            container = self.get_current_container()

            if container:
                labels = container.select("wa-text-view, wa-checkbox, .dict-tradmenu")
                for element in labels:
                    if "class" in element.attrs and 'dict-tradmenu' in element['class']:
                        radio_labels = self.driver.execute_script(f"return arguments[0].shadowRoot.querySelectorAll('label')",
                                                    self.soup_to_selenium(element))
                        filtered_radio = list(
                            filter(lambda x: label_name.lower().strip() == x.text.lower().strip(),
                                    radio_labels))
                        if filtered_radio:
                            [filtered_labels.append(i) for i in filtered_radio]

                    elif element.get('caption') and label_name.lower() == element.get('caption').lower():
                        filtered_labels.append(element)

                if filtered_labels:
                    if len(filtered_labels) > position:
                        label = filtered_labels[position]

                    if type(label) == Tag:
                        label = self.driver.execute_script(f"return arguments[0].shadowRoot.querySelector('label')", self.soup_to_selenium(label))
                else:
                    label = next(iter(self.web_scrap(term=label_name)))

                if position > len(filtered_labels):
                    self.filter_blocked_containers = True
                    return self.log_error(f"Element position not found")

            if label:
                if try_containers_blocked:
                    logger().debug("Element found without blocked-container filtering.")
                break
            
            if time.time() > endtime and not try_containers_blocked:
                self.filter_blocked_containers = False
                try_containers_blocked = True

            elif time.time() > endtime and try_containers_blocked:
                break

        self.filter_blocked_containers = True

        if not label:
            return self.log_error("Couldn't find any labels.")

        if type(label) == Tag:
            bs_label = self.soup_to_selenium(label)

        label_element = bs_label if bs_label else label
        time.sleep(2)
        self.scroll_to_element(label_element)
        self.set_element_focus(label_element)
        self.send_action(action=self.click, element=lambda: label_element)

    def get_current_container(self):
        """
        [Internal]

        An internal method designed to get the current container.
        Returns the BeautifulSoup object that represents this container or NONE if nothing is found.

        :return: The container object
        :rtype: BeautifulSoup object

        Usage:

        >>> # Calling the method:
        >>> container = self.get_current_container()
        """
        soup = self.get_current_DOM()
        containers = self.zindex_sort(soup.select(self.containers_selectors["GetCurrentContainer"]), True)
        return next(iter(containers), None)

    def get_current_container_with_id(self, timeout=None):
        """
        [Internal]

        An internal method designed to get the current container only after it exposes a
        non-empty 'id' attribute. Useful when the container is already present in the DOM
        but its id is set by the framework a few moments later, which would make an
        immediate call to get_current_container() return a container without id.

        :param timeout: The maximum time to wait, in seconds, for the container to have an id. - **Default:** self.config.time_out
        :type timeout: int or float

        :return: The container object that has an id or None if the timeout is reached.
        :rtype: BeautifulSoup object or None

        Usage:

        >>> # Calling the method using the timeout from config.json:
        >>> container = self.get_current_container_with_id()
        >>> # Calling the method with a custom timeout:
        >>> container = self.get_current_container_with_id(timeout=10)
        """
        time_out = timeout if timeout is not None else self.config.time_out
        endtime = time.time() + time_out
        container = None
        container_id = None

        while time.time() < endtime and not container_id:

            try:
                container = self.get_current_container()
                container_id = container.attrs.get('id') if container and hasattr(container, 'attrs') else None
            except Exception as e:
                logger().debug(f"get_current_container_with_id: trying again after exception: {e}")
                container = None
                container_id = None

            if not container_id:
                time.sleep(0.1)

        if not container_id:
            logger().debug(f"get_current_container_with_id: container with id not found after {time_out} seconds. "
                           f"Last container: tag={container.name if container else None}")
            return None

        logger().debug(f"get_current_container_with_id: container found. tag={container.name} / id={container_id}")

        return container

    def get_current_container_without_filter(self):
        """
        [Internal]

        [DEBUG] Temporary method used to investigate SetButton false-positive/negative
        click verification. Calls get_current_container() with filter_blocked_containers
        disabled and logs whether a container with id is found this way.

        :return: The container object
        :rtype: BeautifulSoup object
        """
        container = None
        try:
            self.filter_blocked_containers = False
            container = self.get_current_container()
            if container:
                container_id = container.attrs.get('id') if hasattr(container, 'attrs') else None
                container_tag = container.name if hasattr(container, 'name') else None
                container_blocked = 'blocked' in container.attrs if hasattr(container, 'attrs') else None
                logger().debug(f"  [DEBUG] get_current_container_without_filter: id={container_id} / tag={container_tag} / blocked={container_blocked}")
            else:
                logger().debug("  [DEBUG] get_current_container_without_filter: container not found")
        except Exception as e:
            logger().debug(f"  [DEBUG] get_current_container_without_filter exception: {e}")
        finally:
            self.filter_blocked_containers = True

        return container

    def get_current_shadow_root_container(self):
        """
        [Internal]

        An internal method designed to get the current container.
        Returns the BeautifulSoup object that represents this container or NONE if nothing is found.

        :return: The container object
        :rtype: BeautifulSoup object

        Usage:

        >>> # Calling the method:
        >>> container = self.get_current_container()
        """
        soup = self.get_current_DOM()
        containers = self.zindex_sort(list(filter(lambda x: self.element_is_displayed(x), soup.select("wa-dialog"))), True)        
        return next(iter(containers), None)

    def get_all_containers(self):
        """
        [Internal]

        An internal method designed to get all containers.
        Returns the List of BeautifulSoup object that represents this containers or NONE if nothing is found.

        :return: List containers object
        :rtype: List BeautifulSoup object

        Usage:

        >>> # Calling the method:
        >>> container = self.get_all_containers()
        """
        soup = self.get_current_DOM()
        containers = soup.select(self.containers_selectors["AllContainers"])
        return containers

    def ClickTree(self, treepath, right_click=False, position=1, tree_number=0, try_double_click: bool = False):
        """
        Clicks on TreeView component.

        :param treepath: String that contains the access path for the item separate by ">" .
        :type treepath: str
        :param right_click: Clicks with the right button of the mouse in the last element of the tree.
        :type right_click: bool
        :param position: Position of the element when multiple exist. - **Default:** 1
        :type position: int
        :param tree_number: Tree position for cases where there is more than one tree on screen.
        :type tree_number: int
        :param try_double_click: If True, after 3 single click attempts, tries 3 additional double click attempts using all ClickType variations. - **Default:** False
        :type try_double_click: bool

        Usage:

        >>> # Calling the method:
        >>> oHelper.ClickTree("element 1 > element 2 > element 3")
        >>> # Right Click example:
        >>> oHelper.ClickTree("element 1 > element 2 > element 3", right_click=True)
        """
        self.click_tree(treepath, right_click, position, tree_number, try_double_click=try_double_click)

    def click_tree(self, treepath, right_click, position, tree_number, try_double_click: bool = False):
        """
        [Internal]
        Take treenode and label to filter and click in the toggler element to expand the TreeView.
        """

        logger().info(f"Clicking on Tree: {treepath}")

        hierarchy = None
        elements = []

        position -= 1
        tree_number = tree_number-1 if tree_number > 0 else 0

        # Split the treepath into label segments using '>' not preceded by '-'
        labels = list(map(str.strip, re.split(r'(?<!-)>', treepath)))
        labels = list(filter(None, labels))
        initial_layers = self.check_layers('wa-dialog')
        wait_new_layer = lambda: self.wait_element_timeout( term='wa-dialog', scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                            position=initial_layers + 1, timeout=10,
                                                            presence=True, main_container='body', check_error=False)

        for row, label in enumerate(labels):
            logger().debug("Clicking on tree label: " + label)

            # Normalize the label, collapse multiple spaces into one and trim leading/trailing spaces
            label = re.sub(r'[ ]{2,}', ' ', label).strip()
            label_filtered = label.lower().strip()

            self.wait_blocker()

            # Check if the label is the last item in the path
            last_item = True if row == len(labels) - 1 else False
            success = False
            try_counter = 0

            try:
                if self.tree_base_element and label_filtered == self.tree_base_element[0]:
                    self.scroll_to_element(self.tree_base_element[1])
            except:
                pass

            endtime = time.time() + self.config.time_out
            while ((time.time() < endtime) and (try_counter < 3 and not success)):

                # Get tree node
                tree_node = self.find_tree_bs(label_filtered, tree_number)

                # Filter node elements matching the label and displayed and not hidden
                filtered_nodes = list(filter(
                                    lambda x: label_filtered in re.sub(r'[ ]{2,}', ' ', x.text).lower().strip() and 
                                              self.element_is_displayed(x) and
                                              not x.get_attribute('hidden')
                                , tree_node))

                if filtered_nodes:
                    if position:
                        elements = filtered_nodes[position] if len(filtered_nodes) >= position + 1 else next(iter(filtered_nodes))
                        elements = [elements]
                    else:
                        elements = filtered_nodes

                    if hierarchy:
                        elements = list(filter(                            
                                lambda x: x.get_attribute('hierarchy') and 
                                          x.get_attribute('hierarchy').startswith(hierarchy) and 
                                          x.get_attribute('hierarchy') != hierarchy
                            , elements))

                    for element in elements:
                        if not success:
                            # get node elements to click
                            element_class = self.execute_js_selector('.toggler, .lastchild, .data, label', element, get_all=True)
                            
                            if not element_class:
                                element_class = self.execute_js_selector('.icon', element, get_all=True)
                            
                            if not element_class:
                                if element.get_attribute('icon') != None:
                                    element_class = [element]

                            for element_class_item in element_class:
                                if not success:
                                    try:
                                        element_click = lambda: element_class_item
                                        element_is_closed = lambda: (element.get_attribute('closed') or '').strip().lower() in ('', 'true')
                                        element_is_selected = lambda: element == self.treenode_selected(label_filtered, tree_number)

                                        if last_item:
                                            # Last node: click the item itself.
                                            self.wait_blocker()                                            

                                            is_element_acessible = lambda: not element_is_closed() if self.check_toggler(label_filtered, element) else element_is_selected()
                                            click_try = 0
                                            click_type = 1
                                            max_tries = 6 if try_double_click else 3
                                            while click_try < max_tries and not is_element_acessible():                                                
                                                self.scroll_to_element(element_click())
                                                if click_try < 3:
                                                    logger().debug('Trying to open with one click')
                                                    self.click(element_click(), enum.ClickType.SELENIUM)
                                                elif try_double_click:
                                                    logger().debug(f'Trying to open with double click. ClickType: {click_type}')
                                                    self.double_click(element_click(), enum.ClickType(click_type))
                                                    click_type += 1
                                                    if click_type > 3:
                                                        click_type = 1
                                                click_try += 1
                                            
                                            success = self.check_hierarchy(label_filtered, False) or is_element_acessible()
                                            logger().debug(f'Result of success using hierarchy / element acessible: {success}')

                                            # If dialog layers show up through last click
                                            if not success:
                                                success = wait_new_layer()
                                                logger().debug(f'Result of success using layers / container id: {success}')

                                            if success and right_click:
                                                last_zindex = self.return_last_zindex()
                                                current_zindex = last_zindex
                                                check_popup = lambda: self.element_exists(term=".tmenupopup, wa-menu-popup-item", 
                                                                                          scrap_type=enum.ScrapType.CSS_SELECTOR, 
                                                                                          main_container="body", check_error=False)
                                                
                                                endtime_right_click = time.time() + self.config.time_out / 3
                                                while time.time() < endtime_right_click and (last_zindex >= current_zindex and not check_popup()):
                                                    self.click(element_click(), enum.ClickType.SELENIUM, right_click)
                                                    current_zindex = self.return_last_zindex()
                                        else:
                                            # Intermediate node: expand to reach children.
                                            self.tree_base_element = label_filtered, element_class_item
                                            self.scroll_to_element(element_click())

                                            click_try = 0
                                            while click_try < 3 and (element_is_closed() or not element_is_selected()):
                                                if element_is_closed():
                                                    self.click(element_click(), enum.ClickType.SELENIUM)

                                                element_closed_click = self.execute_js_selector(".toggler, .lastchild, .data", element_click(), get_all=False)

                                                if element_closed_click:
                                                    self.click(element_closed_click(), enum.ClickType.SELENIUM)

                                                click_try += 1
                                            
                                            success = self.check_hierarchy(label_filtered)
                                            logger().debug(f'Result of success using hierarchy: {success}')

                                        try_counter += 1
                                    except Exception as e:
                                        logger().debug(f"click_tree exception suppressed: {type(e).__name__}: {e}")

                                if not success:
                                    try:
                                        element_click = lambda: self.soup_to_selenium(element_class_item.parent)
                                        self.scroll_to_element(element_click())
                                        self.click(element_click(), enum.ClickType.SELENIUM)
                                        success = self.clicktree_status_selected(label_filtered) if last_item and not self.check_toggler(label_filtered, element_click()) else self.check_hierarchy(label_filtered)
                                    except:
                                        pass

            if not last_item:
                treenode_selected = self.treenode_selected(label_filtered, tree_number)
                if treenode_selected:
                    hierarchy = treenode_selected.get_attribute('hierarchy')

        if not success:
            self.log_error(f"Couldn't click on tree element {label}.")

    def find_tree_bs(self, label, tree_number):
        """
        [Internal]

        Search the label string in current container and return a treenode element.
        """
        logger().debug("Searching tree node: " + label)

        tree_node = ""

        self.wait_blocker()

        self.wait_element(term=label, scrap_type=enum.ScrapType.MIXED, optional_term=".dict-ttree")

        endtime = time.time() + self.config.time_out

        while (time.time() < endtime and not tree_node):

            try:
                container = self.get_current_container()

                if not container:
                    continue

                tree = container.select("wa-tree")
                if len(tree) > tree_number:
                    tree_selenium = self.soup_to_selenium(tree[tree_number])
                    if not tree_selenium:
                        continue
                    tree_node = self.execute_js_selector('wa-tree-node',
                                                tree_selenium, get_all=True)
            except Exception as e:
                logger().debug(f"find_tree_bs retry suppressed: {type(e).__name__}: {e}")

        if not tree_node:
            self.log_error("Couldn't find tree element.")

        logger().debug(f"Tree node found for label: {label}")
        return(tree_node)

    def clicktree_status_selected(self, label_filtered, check_expanded=False):
        """
        [Internal]
        """
        success = None

        treenode_selected = self.treenode_selected(label_filtered)

        if not check_expanded:
            return True if treenode_selected else False
        else:
            tree_selected = self.execute_js_selector('span[class~=toggler]', treenode_selected, get_all=False)
            if tree_selected:
                return not treenode_selected.get_attribute('closed')

    def check_toggler(self, label_filtered, element):
        """
        [Internal]
        """
        return True if self.execute_js_selector('span[class~=toggler]', element, get_all=False) else False


    def treenode_selected(self, label_filtered, tree_number=0):
        """
        [Internal]
        Returns a tree node selected by label
        """

        ttreenode = self.treenode(tree_number)

        treenode_selected = list(filter(lambda x: "selected" in x.get_attribute('class') or x.get_attribute('selected'), ttreenode))

        return next(iter(list(filter(lambda x: label_filtered == re.sub(r'[ ]{2,}', ' ', x.text).lower().strip(), treenode_selected))), None)

    def treenode(self, tree_number=0):
        """
        [Internal]

        Returns tree node elements from the current container.

        :param tree_number: Index of the tree in the container when multiple trees are present. - **Default:** 0
        :type tree_number: int

        :return: List of tree node elements.
        :rtype: list
        """

        container = self.get_current_container()

        tr = []

        if container:
            bs_tree_node = container.select('wa-tree')
            if bs_tree_node and len(bs_tree_node) > tree_number:
                tr = self.driver.execute_script(f"return arguments[0].shadowRoot.querySelectorAll('wa-tree-node')", self.soup_to_selenium(bs_tree_node[tree_number]))
        return tr

    def check_hierarchy(self, label, check_expanded=True):
        """
        [Internal]

        Checks if a tree node with the given label has child nodes (hierarchy), indicating it can be expanded.

        :param label: The label of the tree node to check.
        :type label: str
        :param check_expanded: Whether to also check if node is expanded. - **Default:** True
        :type check_expanded: bool

        :return: True if hierarchy exists or node is expanded, False otherwise.
        :rtype: bool
        """

        counter = 1

        node_check = None

        while (counter <= 3 and not node_check):
            treenode_parent_id = self.treenode_selected(label)
            if treenode_parent_id:
                treenode_parent_id = treenode_parent_id.get_attribute('id')
                treenode = list(filter(lambda x: self.element_is_displayed(x), self.treenode()))
                node_check = next(iter(list(filter(lambda x: treenode_parent_id == x.get_attribute('parentid'),
                                                    treenode))), None)
            counter += 1

        return True if node_check else self.clicktree_status_selected(label, check_expanded)

    def GridTree(self, column, tree_path, right_click=False):
        """
        Clicks on Grid TreeView component.

        :param column: The column that contains the tree path to navigate.
        :type column: str
        :param tree_path: String that contains the access path for the item separate by ">" .
        :type tree_path: str
        :param right_click: Clicks with the right button of the mouse in the last element of the tree.
        :type right_click: bool

        Usage:

        >>> # Calling the method:
        >>> oHelper.GridTree("element 1 > element 2 > element 3")
        >>> # Right GridTree example:
        >>> oHelper.GridTree("element 1 > element 2 > element 3", right_click=True)

        """

        endtime = time.time() + self.config.time_out

        tree_list = list(map(str.strip, tree_path.split(">")))
        last_item = tree_list.pop()

        grid_selectors = '.dict-tcbrowse' if self.webapp_shadowroot() else '.tcbrowse'

        while (time.time() < endtime and tree_list):

            len_grid_lines = self.expand_treeGrid(column, tree_list[0])

            grid = self.get_grid(grid_element=grid_selectors)

            self.wait_blocker()

            if self.lenght_grid_lines(grid) > len_grid_lines:
                tree_list.remove(tree_list[0])
            else:
                len_grid_lines = self.expand_treeGrid(column, tree_list[0])
                tree_list.remove(tree_list[0])

        grid = self.get_grid(grid_element=grid_selectors)
        column_index = self.search_column_index(grid, column)

        div = self.search_grid_by_text(grid, last_item, column_index)

        if div:
            if self.webapp_shadowroot():
                time.sleep(2)
                self.click((div), enum.ClickType.SELENIUM, right_click)
            else:
                self.wait_until_to(expected_condition="element_to_be_clickable", element=div, locator=By.XPATH)
                div_s = self.soup_to_selenium(div)
                time.sleep(2)
                self.click((div_s), enum.ClickType.SELENIUM, right_click)

    def expand_treeGrid(self, column, item):
        """
        [Internal]

        Search for a column and expand the tree
        Returns len of grid lines

        """

        grid_selectors = '.dict-tcbrowse' if self.webapp_shadowroot() else '.tcbrowse'

        grid = self.get_grid(grid_element = grid_selectors)
        column_index = self.search_column_index(grid, column)
        len_grid_lines = self.lenght_grid_lines(grid)
        div = self.search_grid_by_text(grid, item, column_index)

        if div:
            if self.webapp_shadowroot():
                div.click()
                ActionChains(self.driver).send_keys(Keys.ENTER).perform()
                self.wait_gridTree(len_grid_lines, timeout=10)
            else:
                line = div.parent.parent
                td = next(iter(line.select('td')), None)
                self.expand_tree_grid_line(td)
                self.wait_gridTree(len_grid_lines)

        return len_grid_lines

    def expand_tree_grid_line(self, element_soup):
        """
        [Internal]
        Click on a column and send the ENTER key

        """
        self.wait_until_to(expected_condition="element_to_be_clickable", element = element_soup, locator = By.XPATH )
        element_selenium = lambda: self.soup_to_selenium(element_soup)
        element_selenium().click()
        self.wait_blocker()
        self.wait_until_to(expected_condition="element_to_be_clickable", element = element_soup, locator = By.XPATH )
        ActionChains(self.driver).send_keys(Keys.ENTER).perform()

    def wait_gridTree(self, n_lines, timeout=None):
        """
        [Internal]
        Wait until the GridTree line count increases or decreases.

        """

        timeout = self.config.time_out if not timeout else timeout

        grid_selectors = '.dict-tcbrowse' if self.webapp_shadowroot() else '.tcbrowse'

        endtime = time.time() + timeout
        grid = self.get_grid(grid_element=grid_selectors)

        while (time.time() < endtime and n_lines == self.lenght_grid_lines(grid) ):
            grid = self.get_grid(grid_element=grid_selectors)


    def search_grid_by_text(self, grid, text, column_index):
        """
        [Internal]
        Searches for text in grid columns
        Returns the div containing the text

        """
        if self.webapp_shadowroot():
            columns_list = self.execute_js_selector('td', self.soup_to_selenium(grid))
            element = next(iter(list(filter(lambda x: text.strip() == x.text.strip(), columns_list))), None)
            if element:
                return element

        else:
            columns_list = grid.select('td')

            columns_list_filtered = list(filter(lambda x: int(x.attrs['id']) == column_index  ,columns_list))
            div_list = list(map(lambda x: next(iter(x.select('div')), None)  ,columns_list_filtered))
            div = next(iter(list(filter(lambda x: (text.strip() == x.text.strip() and x.parent.parent.attrs['id'] != '0', div_list))), None))
            return div

    def lenght_grid_lines(self, grid):
        """
        [Internal]
        Returns the leght of grid.

        """
        if self.webapp_shadowroot():
            logger().debug(f"Starting line count")
            before_texts, _, down_count = self._scroll_and_collect_grid_lines(grid, row_num=None)
            logger().debug(f"Count completed. Total lines: {len(before_texts)}, down_count: {down_count}")
            return len(before_texts)
        else:
            return len(grid.select("tbody tr"))

    def TearDown(self):
        """
        Closes the webdriver and ends the test case.

        Usage:

        >>> #Calling the method
        >>> self.TearDown()
        """

        if self.config.new_log:
            self.execution_flow()

        if self.config.smart_test:
            self.log.log_exec_file()

        if self.config.log_info_config:
            self.set_log_info_config()

        webdriver_exception = None
        timeout = 1500
        string = self.language.codecoverage #"Aguarde... Coletando informacoes de cobertura de codigo."
        if self.config.new_home:
            term = "[class*='card-wrapper']"
            twebview = True
        else:
            term = '.dict-tmenu' if self.webapp_shadowroot() else '.tmenu'
            twebview = False

        if self.config.coverage:
            try:
                self.driver_refresh()
            except WebDriverException as e:
                logger().exception(str(e))
                webdriver_exception = e

            if 'POUILogin' in self.config.json_data and self.config.json_data['POUILogin'] == True:
                self.config.poui_login = True
            else:
                self.config.poui_login = False

            if webdriver_exception:
                message = f"Wasn't possible execute self.driver.refresh() Exception: {next(iter(webdriver_exception.msg.split(':')), None)}"
                logger().debug(message)

            if not webdriver_exception and not self.tss:
                self.user_screen()
                self.environment_screen()
                endtime = time.time() + self.config.time_out
                while (time.time() < endtime and (
                not self.element_exists(term=term, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body", twebview=twebview))):
                    self.close_screen_before_menu()
                self.Finish()
            elif not webdriver_exception:
                self.SetupTSS(self.config.initial_program, self.config.environment )
                self.SetButton(self.language.exit)
                self.SetButton(self.language.yes)

        if len(self.log.table_rows[1:]) > 0 and not self.log.has_csv_condition():
            self.log.generate_log()

        if self.config.num_exec:
            if not self.num_exec.post_exec(self.config.url_set_end_exec, 'ErrorSetFimExec'):
                self.restart_counter = 3
                self.log_error(f"WARNING: Couldn't possible send num_exec to server please check log.")

            if self.config.check_dump:
                self.check_dmp_file()

        try:
            self.driver.close()
        except Exception as e:
            logger().exception(f"Warning tearDown Close {str(e)}")

    def containers_filter(self, containers):
        """
        [Internal]
        Filter and remove tsvg class an return a container_filtered

        Usage:

        >>> #Calling the method
        >>> containers = self.containers_filter(containers)
        """
        class_remove = "tsvg"
        container_filtered = []

        for container in containers:
            iscorrect = True
            if self.webapp_shadowroot():
                selector = "wa-panel"
            else:
                selector = "div"
            container_class = list(filter(lambda x: "class" in x.attrs, container.select(selector)))
            if list(filter(lambda x: class_remove in x.attrs['class'], container_class)):
                iscorrect = False
            if iscorrect:
                container_filtered.append(container)

        return container_filtered


    def filter_label_element(self, label_text, container, position,
                             twebview=False, label_selector=''):
        """
        [Internal]
        Filter and remove a specified character with regex, return only displayed elements if > 1.

        Usage:

        >>> #Calling the method
        >>> elements = self.filter_label_element(label_text, container)
        """

        elements = None
        position -= 1
        if label_selector:
            term = label_selector
        else:
            term = "wa-text-view, wa-checkbox, wa-button, wa-tree"

        shadow_root = not twebview

        if self.webapp_shadowroot(shadow_root=shadow_root):
            sl_term = label_text
            regex = r"(<[^>]*>)?([\?\*\.\:]+)?"
            label_text =  re.sub(regex, '', label_text)

            wa_text_view = container.select(term)
            wa_text_view_filtered = list(filter(lambda x: hasattr(x, 'caption') and x.get('caption') and re.sub(regex, '', x['caption']).lower().strip().startswith(label_text.lower().strip()), wa_text_view))

            if len(wa_text_view_filtered) > 1:
                wa_text_view_filtered = list(filter(lambda x:  hasattr(x, 'caption') and x.get('caption') and re.sub(regex, '', x['caption']).lower().strip() == (label_text.lower().strip()), wa_text_view))

            if not wa_text_view_filtered:
                wa_text_view = container.select('label, span')
                wa_text_view_filtered = list(filter(lambda x: re.sub(regex, '', x.text).lower().strip() == label_text.lower().strip(), wa_text_view))
                if not wa_text_view_filtered and not label_selector:
                   wa_text_view_filtered= self.selenium_web_scrap(term=sl_term, container=container, optional_term='wa-radio, wa-tree, wa-tgrid')

            if wa_text_view_filtered and len(wa_text_view_filtered)-1 >= position:
                return [wa_text_view_filtered[position]]

            if container:
                elements = list(map(lambda x: self.find_first_wa_panel_parent(x),
                                container.find_all(text=re.compile(f"^{re.escape(label_text)}" + r"([\s\?:\*\.]+)?"))))
        else:
            elements = list(map(lambda x: self.find_first_div_parent(x), container.find_all(text=re.compile(f"^{re.escape(label_text)}" + r"([\s\?:\*\.]+)?"))))

        if elements:
            return list(filter(lambda x: self.element_is_displayed(x), elements)) if len(elements) > 1 else elements

    def filter_is_displayed(self, elements):
        """
        [Internal]
        Returns only displayed elements.

        Usage:

        >>> #Calling the method
        >>> elements = self.filter_is_displayed(elements)
        """
        return list(filter(lambda x: self.element_is_displayed(x), elements))

    def element_is_displayed(self, element=None, twebview=False):
        """
        [Internal]

        """
        try:
            if type(element) == Tag:
                element_selenium = self.soup_to_selenium(element, twebview)
            else:
                element_selenium = element

            if isinstance(element, list):
                call_stack = list(filter(lambda x: 'webapp_internal.py' == x.filename.split(self.replace_slash('\\'))[-1], inspect.stack()))
                for n in call_stack: logger().debug(f'element_is_displayed Error: {str(n.function)}')
                element_selenium = next(iter(element),None)

            if element_selenium:
                return element_selenium.is_displayed()
            else:
                return False
        except Exception as e:
            # Usa apenas a mensagem (sem o stacktrace) quando disponivel.
            error_message = getattr(e, "msg", None) or str(e)
            error_message = error_message.split("Stacktrace:")[0].strip()
            logger().debug(f'element_is_displayed exception: {error_message}')
            return False


    def element_is_on_top(self, element=None, twebview=False):
        """
        [Internal]

        Checks whether the element is actually the topmost element at its center
        point, i.e. it is not covered/intercepted by another element (which would
        cause an ElementClickInterceptedException). Uses document.elementFromPoint
        via JavaScript, since is_displayed() may return false positives.
        """
        if type(element) == Tag:
            element_selenium = self.soup_to_selenium(element, twebview)
        elif isinstance(element, list):
            element_selenium = next(iter(element), None)
        else:
            element_selenium = element

        if not element_selenium:
            return False

        try:
            # No Webapp 26.x o wa-webview da toolbar POUI (app_name=toolbar_*) cobre a janela inteira
            # (fundo transparente) e alterna o z-index entre 3068 (acima do workspace) e 3016 (abaixo).
            # Enquanto esta acima, o elementFromPoint devolve a toolbar em vez do botao. Essa camada
            # nao e um overlay real do botao, entao e ignorada ao procurar o elemento no topo.
            result = self.driver.execute_script("""
                const el = arguments[0];
                if (!el) return [false, false];
                const r = el.getBoundingClientRect();
                if (r.width === 0 || r.height === 0) return [false, false];
                const isToolbar = n => !!n && n.tagName === 'WA-WEBVIEW'
                    && /app_name=toolbar_/i.test(n.getAttribute('src') || '');
                const stack = document.elementsFromPoint(r.left + r.width/2, r.top + r.height/2);
                const topo = stack.find(n => !isToolbar(n));
                const ignored = stack.some(isToolbar);
                return [!!topo && (topo === el || el.contains(topo)), ignored];
            """, element_selenium)
            is_on_top, toolbar_ignored = bool(result[0]), bool(result[1])
            logger().debug(f"element_is_on_top return: {is_on_top}" + (" (toolbar layer ignored)" if toolbar_ignored else ""))
            return is_on_top
        except Exception as e:
            logger().debug(f"element_is_on_top Error: {str(e)}")
            return False


    def search_text(self, selector, text):
        """
        [Internal]
        Return a element based on text and selector.

        Usage:

        >>> #Calling the method
        >>> element = self.search_text(selector, text)
        """
        container = self.get_current_container()

        if container:
            container_selector = container.select(selector)

            if container_selector:
                self.wait_element_timeout(term=text, scrap_type=enum.ScrapType.MIXED,
                 optional_term=".tsay", timeout=10, step=1, main_container="body", check_error = False)

            return next(iter(list(filter(lambda x: text in re.sub(r"\t|\n|\r", " ", x.text), container_selector))), None)

    def pop_dict_itens(self, dict_, element_id):
        """
        [Internal]
        """
        new_dictionary = {k: v  for k, v in dict_.items() if v == element_id}

        for key in list(new_dictionary.keys()):
            dict_.pop(key)

        return dict_

    def get_program_name(self):
        """
        [Internal]
        """
        stack_item_splited = next(iter(map(lambda x: x.filename.split(self.replace_slash("\\")), filter(lambda x: "TESTSUITE.PY" in x.filename.upper() or "TESTCASE.PY" in x.filename.upper(), inspect.stack()))), None)

        if stack_item_splited:
            get_file_name = next(iter(list(map(lambda x: "TESTSUITE.PY" if "TESTSUITE.PY" in x.upper() else "TESTCASE.PY", stack_item_splited))))

            program_name = next(iter(list(map(lambda x: re.findall(fr"(\w+)(?:{get_file_name})", x.upper()), filter(lambda x: ".PY" in x.upper(), stack_item_splited)))), None)

            if program_name:
                return next(iter(program_name))
            else:
                return None
        else:
            return None

    def GetText(self, string_left="", string_right=""):
        """
        This method returns a string from modal based on the string in the left or right position that you send on parameter.

        If the string_left was filled then the right side content is return.

        If the string_right was filled then the left side content is return.

        If no parameter was filled so the full content is return.

        :param string_left: String of the left side of content.
        :type string_left: str
        :param string_right: String of the right side of content.
        :type string_right: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.GetText(string_left="Left Text", string_right="Right Text")
        >>> oHelper.GetText(string_left="Left Text")
        >>> oHelper.GetText()
        """

        return self.get_text(string_left, string_right)

    def get_text(self, string_left, string_right):
        """
        [Internal]

        Returns text content from a label element in the current container, optionally extracting
        a substring using left and/or right boundary strings.

        :param string_left: The left boundary string. Content to its right is returned.
        :type string_left: str
        :param string_right: The right boundary string. Content to its left is returned.
        :type string_right: str

        :return: The extracted text content.
        :rtype: str
        """

        string = ""

        if string_left:
            string = string_left
        elif string_right:
            string = string_right

        labels = self.web_scrap(term=string, scrap_type=enum.ScrapType.MIXED,
                                optional_term=".tsay, .tgroupbox, wa-text-view, label",
                                main_container=self.containers_selectors["GetCurrentContainer"], check_help=False)

        if labels:
            if string:
                label = next(iter(list(filter(lambda x: string.lower() in x.text.lower(), labels))))
                return self.get_text_position(label.text, string_left, string_right)
            else:
                return next(iter(labels)).text

    def get_text_position(self, text="", string_left="", string_right=""):
        """
        [Internal]

        Returns the substring of text based on left and right boundary strings.

        :param text: The full text from which to extract a substring.
        :type text: str
        :param string_left: Boundary on the left; text to the right of this string is returned.
        :type string_left: str
        :param string_right: Boundary on the right; text to the left of this string is returned.
        :type string_right: str

        :return: The extracted substring.
        :rtype: str
        """
        if string_left and string_right:
            return text[len(string_left):text.index(string_right)].strip()
        elif string_left:
            return text[len(string_left):].strip()
        elif string_right:
            return text[:-len(string_right)].strip()

    def wait_smart_erp_environment(self):
        """
        [Internal]
        """
        content = False
        endtime = time.time() + self.config.time_out

        logger().debug("Waiting for SmartERP environment assembly")

        while not content and (time.time() < endtime):
            try:
                soup = self.get_current_DOM()

                content = True if next(iter(soup.select("img[src*='resources/images/parametersform.png']")), None) else False
            except AttributeError:
                pass

    def wait_until_to(self, expected_condition = "element_to_be_clickable", element = None, locator = None , timeout=False):
        """
        [Internal]

        This method is responsible for encapsulating "wait.until".
        """

        expected_conditions_dictionary = {

            "element_to_be_clickable" : EC.element_to_be_clickable,
            "presence_of_all_elements_located" : EC.presence_of_all_elements_located,
            "visibility_of" : EC.visibility_of,
            "alert_is_present" : EC.alert_is_present,
            "visibility_of_element_located" : EC.visibility_of_element_located
        }

        if not element and expected_condition != "alert_is_present" : self.log_error("Error method wait_until_to() - element is None")

        element = xpath_soup(element) if locator == By.XPATH else element

        if timeout:
            setattr(self.wait, '_timeout', self.config.time_out / 10)

        try:

            if locator:
                self.wait.until(expected_conditions_dictionary[expected_condition]((locator, element)))
            elif element:
                self.wait.until(expected_conditions_dictionary[expected_condition]( element() ))
            elif expected_condition == "alert_is_present":
                self.wait.until(expected_conditions_dictionary[expected_condition]())

        except TimeoutException as e:
            logger().exception(f"Warning waint_until_to TimeoutException - Expected Condition: {expected_condition}")
            pass
        except StaleElementReferenceException as e:
            logger().exception(f"Element is stale, skipping...")
            pass

        if timeout:
            setattr(self.wait, '_timeout', self.config.time_out)


    def CheckHelp(self, text, button, text_help, text_problem, text_solution, verbosity):
        """
        Checks if some help screen is present in the screen at the time and takes an action.

        :param text: Text to be checked.
        :type text: str
        :param text_help: Only the help text will be checked.
        :type text_help: str
        :param text_problem: Only the problem text will be checked.
        :type text_problem: str
        :param text_solution: Only the solution text will be checked.
        :type text_solution: str
        :param button: Button to be clicked.
        :type button: str
        :param verbosity: Check the text with high accuracy.
        :type verbosity: bool

        Usage:

        >>> # Calling method to check all window text.
        >>> oHelper.CheckHelp("TK250CADRE Problema: Essa reclamação já foi informada anteriormente. Solução: Informe uma reclamação que ainda não tenha sido cadastrada nessa tabela.", "Fechar")
        >>> # Calling method to check help text only.
        >>> oHelper.CheckHelp(text_help="TK250CADRE", button="Fechar")
        >>> # Calling method to check problem text only.
        >>> oHelper.CheckHelp(text_problem="Problema: Essa reclamação já foi informada anteriormente.", button="Fechar")
        >>> # Calling method to check problem text only.
        >>> oHelper.CheckHelp(text_solution="Solução: Informe uma reclamação que ainda não tenha sido cadastrada nessa tabela.", button="Fechar")
        >>> # Calling the method to check only the problem text with high precision.
        >>> oHelper.CheckHelp(text_problem="Problema: Essa reclamação já foi informada anteriormente.", button="Fechar", verbosity=True)
        """

        text_help_extracted     = ""
        text_problem_extracted  = ""
        text_solution_extracted = ""
        extracted_text = ""
        expected_text = ""
        help_is_closed = False    
        container_text = ""    

        endtime = time.time() + self.config.time_out
        while(time.time() < endtime and not help_is_closed):

            logger().info(f"Checking Help on screen: '{text or text_help or text_problem or text_solution}'")
            
            label_term = ".dict-tsay" if self.webapp_shadowroot() else ".tsay"
            
            self.wait_element_timeout(term=text or text_help or text_problem or text_solution, 
                                      scrap_type=enum.ScrapType.MIXED, timeout=2.5, step=0.5,
                                      optional_term=label_term, check_error=False)
            
            
            button = self._get_single_button().text if not button else button
            
            container_text = self._get_container_text(label_term)
            container_id = self.get_current_container().get('id')
            text_help_extracted, text_problem_extracted, text_solution_extracted = self._extract_help_text(container_text)

            if text_help:
                expected_text = text_help
                extracted_text = text_help_extracted
            elif text_problem:
                expected_text = text_problem
                extracted_text = text_problem_extracted
            elif text_solution:
                expected_text = text_solution
                extracted_text = text_solution_extracted
            else:
                expected_text = text
                extracted_text = container_text

            if extracted_text:
                # A condition is missing to check if the text is present. 
                # However, adding it will cause errors in scripts that run without problems.
                self._check_text_container(expected_text, extracted_text, container_text, verbosity)
                self.SetButton(button, check_error=False)
                help_is_closed = self._check_help_is_closed(container_id, label_term, expected_text)

        if not help_is_closed:
            self.log_error(f"Couldn't find: '{text}', text on display window is: '{container_text}'")

    def _get_single_button(self):
        """
        [Internal]
        
        Finds and returns the first button with non-empty text in the current container.
        
        :return: The first button element with text.
        :rtype: BeautifulSoup object
        """
        container = self.get_current_container()
        buttons = container.select("button")
        button_filtered = next(iter(filter(lambda x: x.text != "", buttons)))
        if not button_filtered:
            self.log_error(f"Couldn't find button")
        return button_filtered
    
    def _get_container_text(self, label_term:str) -> str:
        """
        [Internal]
        
        Extracts and concatenates all text from label elements in the current container.
        
        :param label_term: CSS selector for label elements.
        :type label_term: str
        :return: Concatenated text from all label elements.
        :rtype: str
        """
        regex = r"(<[^>]*>)"
        container = self.get_current_container()
        elements = container.select(label_term)
        container_text = ''

        for x in range(len(elements)):
            caption_text = elements[x].get('caption')
            if self.webapp_shadowroot() and caption_text:
                container_text += re.sub(regex, ' ', caption_text) + ' '
            else:
                container_text += elements[x].text + ' '

        return container_text

    def _extract_help_text(self, container_text:str) -> tuple[str, str, str]:
        """
        [Internal]
        
        Parses container text into help, problem, and solution sections using language markers.
        
        :param container_text: Full text from container.
        :type container_text: str
        :return: Tuple containing (help_text, problem_text, solution_text).
        :rtype: tuple[str, str, str]
        """
        text_help_extracted = ''
        text_problem_extracted = ''
        text_solution_extracted = ''

        try:
            if self.language.checkproblem in container_text:
                text_help_extracted = container_text[
                                        container_text.index(self.language.checkhelp):container_text.index(
                                            self.language.checkproblem)]
            else:
                text_help_extracted = container_text[container_text.index(self.language.checkhelp):]

            if self.language.checksolution in container_text:
                text_problem_extracted = container_text[
                                            container_text.index(self.language.checkproblem):container_text.index(
                                                self.language.checksolution)]
            else:
                text_problem_extracted = container_text[container_text.index(self.language.checkproblem):]

            text_solution_extracted = container_text[container_text.index(self.language.checksolution):]

        except:
            pass

        finally:
            return text_help_extracted, text_problem_extracted, text_solution_extracted

    def _check_text_container(self, expected_text, extracted_text, container_text, verbosity:bool = False):
        """
        [Internal]
        
        Validates if expected text is present in extracted text with optional space removal.
        
        :param expected_text: Expected text from user.
        :type expected_text: str
        :param extracted_text: Text extracted from container.
        :type extracted_text: str
        :param container_text: Full container text for logging.
        :type container_text: str
        :param verbosity: If False, removes spaces for comparison.
        :type verbosity: bool
        :return: True if text is found, False otherwise.
        :rtype: bool
        """
        clean_expected_text = expected_text.replace(" ","") if verbosity == False else expected_text
        clean_extracted_text = extracted_text.replace(" ","") if verbosity == False else extracted_text
        success = False

        if clean_expected_text in clean_extracted_text:
            logger().info(f"Help on screen Checked!")
            success = True
        
        if not success:
            logger().debug(f"Couldn't find: '{expected_text}', text on display window is: '{container_text}'")

        return success

    def _check_help_is_closed(self, container_id:str, label_term:str, expected_text:str, timeout:int = 2) -> bool:
        """
        [Internal]
        
        Verifies if help modal was closed by checking container ID change or text disappearance.
        
        :param container_id: Original container ID before closing.
        :type container_id: str
        :param label_term: CSS selector for label elements.
        :type label_term: str
        :param expected_text: Expected text that should disappear.
        :type expected_text: str
        :param timeout: Time to wait for closure verification.
        :type timeout: int
        :return: True if help modal was closed, False otherwise.
        :rtype: bool
        """
        time.sleep(1)

        # Check if the container ID changed. If different, the help was closed.
        if container_id != self.get_current_container().get('id'):
            return True

        # Check if the text disappeared from container. If not found, the help was closed.
        container_text = self._get_container_text(label_term)
        if not self._check_text_container(expected_text=expected_text,
                                            extracted_text=container_text,
                                            container_text=container_text):
            return True

        logger().info(f"Help isn't closed!")        
        return False
    
    def ClickMenuPopUpItem(self, label, right_click, position = 1):
        """
        Clicks on MenuPopUp Item based on a text label.

        :param label: Text of the menu item to be clicked.
        :type label: str
        :param right_click: If True, performs a right-click instead of a left-click.
        :type right_click: bool
        :param position: Index of the menu item when multiple items share the same label. - **Default:** 1
        :type position: int

        Usage:

        >>> # Calling the method.
        >>> oHelper.ClickMenuPopUpItem("Label")
        >>> # Calling the method using position.
        >>> oHelper.ClickMenuPopUpItem("Label", position = 2)
        """
        position -= 1

        self.wait_element(term=label, scrap_type=enum.ScrapType.MIXED, main_container="body", optional_term=".tmenupopup, wa-menu-popup-item")

        label = label.lower().strip()

        endtime = time.time() + self.config.time_out

        tmenupopupitem_filtered = ""

        while(time.time() < endtime and not tmenupopupitem_filtered):

            tmenupopupitem = self.tmenupopupitem()

            if tmenupopupitem:

                tmenupopupitem_displayed = list(filter(lambda x: self.element_is_displayed(x), tmenupopupitem))

                tmenupopupitem_filtered = list(filter(lambda x: x.get('caption').lower().replace('<u>', '').replace('</u>','').strip() and x['caption'].lower().replace('<u>', '').replace('</u>','').strip() == label, tmenupopupitem_displayed))
                if not tmenupopupitem_filtered:
                    tmenupopupitem_filtered = list(filter(lambda x: x.text.lower().strip() == label, tmenupopupitem_displayed))

                if tmenupopupitem_filtered and len(tmenupopupitem_filtered) -1 >= position:
                    tmenupopupitem_filtered = tmenupopupitem_filtered[position]

        if not tmenupopupitem_filtered:
            self.log_error(f"Couldn't find tmenupopupitem: {label}")

        tmenupopupitem_element = lambda: self.soup_to_selenium(tmenupopupitem_filtered)

        if right_click:
            self.click(tmenupopupitem_element(), right_click=right_click)
        else:
            self.click(tmenupopupitem_element())

    def tmenupopupitem(self):
        """
        [Internal]

        Returns all popup menu items from the page body.

        :return: List of BeautifulSoup objects representing popup menu items.
        :rtype: list
        """

        soup = self.get_current_DOM()

        body = next(iter(soup.select("body")))

        return body.select(".tmenupopupitem, wa-menu-popup-item")

    def get_release(self):
        """
        Gets the current release of the Protheus.

        :return: The current release of the Protheus.
        :rtype: str

        Usage:

        >>> # Calling the method:
        >>> self.get_release()
        >>> # Conditional with method:
        >>> # Situation: Have a input that only appears in release greater than or equal to 12.1.023
        >>> if self.get_release() >= '12.1.023':
        >>>     self.click(element)
        """

        return self.log.release

    def try_click(self, element):
        """
        [Internal]
        """
        try:
            self.soup_to_selenium(element).click()
        except:
            pass

    def on_screen_enabled(self, elements):
        """
        [Internal]

        Returns a list if selenium displayed and enabled methods is True.
        """
        if elements:
            is_displayed = list(filter(lambda x: self.element_is_displayed(x), elements))

            return list(filter(lambda x: self.soup_to_selenium(x).is_enabled(), is_displayed))

    def update_password(self):
        """
        [Internal]
        Update the password in the Protheus password change request screen
        """
        container = self.get_current_container()
        if container and self.element_exists(term=self.language.change_password, scrap_type=enum.ScrapType.MIXED, main_container=".tmodaldialog, wa-dialog", optional_term=".tsay, wa-text-view"):
            user_login = self.GetValue(self.language.user_login)
            if user_login == self.config.user or self.config.user.lower() == "admin":
                self.SetValue(self.language.current_password, self.config.password)
                self.SetValue(self.language.nem_password, self.config.password)
                self.SetValue(self.language.confirm_new_password, self.config.password)
                self.SetButton(self.language.finish)
                self.wait_element(self.language.database, main_container=".twindow")

    def ClickListBox(self, text):
        """
        Clicks on Item based in a text in a window tlistbox

        :param text: Text in windows to be clicked.
        :type text: str

        Usage:

        >>> # Calling the method.
        >>> oHelper.ClickListBox("text")
        """

        self.wait_element(term='.tlistbox, .dict-tlistbox', scrap_type=enum.ScrapType.CSS_SELECTOR, main_container=".tmodaldialog, wa-dialog")
        container = self.get_current_container()
        term = '.dict-tlistbox' if self.webapp_shadowroot() else '.tlistbox'

        tlist = container.select(term)

        if self.webapp_shadowroot():
            list_option = next(iter(list(map(lambda x: self.execute_js_selector('option', self.soup_to_selenium(x)), tlist))))
        else:
            list_option = next(iter(list(filter(lambda x: x.select('option'), tlist))))

        list_option_filtered = list(filter(lambda x: self.element_is_displayed(x), list_option))
        element = next(iter(filter(lambda x: x.text.strip() == text.strip(), list_option_filtered)), None)

        if self.webapp_shadowroot():
            element_selenium = element
        else:
            element_selenium = self.soup_to_selenium(element)
            self.wait_until_to(expected_condition="element_to_be_clickable", element = element, locator = By.XPATH )

        element_selenium.click()

    def ClickImage(self, img_name, double_click=False):
        """
        Clicks in an Image button. They must be used only in case that 'ClickIcon' doesn't  support.
        :param img_name: Image to be clicked.
        :type img_name: src

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickImage("img_name")
        >>> oHelper.ClickImage("img_name",double_click=True)
        """
        if self.webapp_shadowroot():
            term=".dict-tbtnbmp2"
        else:
            term="div.tbtnbmp > img, div.tbitmap > img"

        self.wait_element(term, scrap_type=enum.ScrapType.CSS_SELECTOR, main_container =  self.containers_selectors["ClickImage"])

        success = None
        endtime = time.time() + self.config.time_out

        while(time.time() < endtime and not success):

            img_list = self.web_scrap(term, scrap_type=enum.ScrapType.CSS_SELECTOR , main_container = self.containers_selectors["ClickImage"])
            if self.webapp_shadowroot():
                img_list_filtered = list(filter(lambda x: img_name == x.previous.get('caption'), img_list))
            else:
                img_list_filtered = list(filter(lambda x: img_name == self.img_src_filtered(x),img_list))
            img_soup = next(iter(img_list_filtered), None)

            if img_soup:
                    element_selenium = lambda: self.soup_to_selenium(img_soup)
                    self.set_element_focus(element_selenium())
                    self.wait_until_to(expected_condition="element_to_be_clickable", element = img_soup, locator = By.XPATH, timeout=True)
                    if double_click:
                        success = self.double_click(element_selenium())
                    else:
                        success = self.click(element_selenium())
        return success

    def ClickMenuFunctional(self,menu_name,menu_option):

        regex = r"•."

        if self.webapp_shadowroot():
            class_selector = '.dict-tpanel > .dict-tsay'
        else:
            class_selector = '.tpanel > .tsay'

        endtime = time.time() + self.config.time_out
        soup = self.get_current_DOM()
        class_menu_itens = soup.select(class_selector)

        if self.webapp_shadowroot():
            name_title = next(iter(list(filter(lambda x: x.get('caption') and x['caption'].lower().strip() == menu_name.lower().strip(), class_menu_itens))), None)
            text_name_title = name_title.get('caption')
        else:
            menu_titles = list(filter(lambda x: 'font-size: 16px' in x.attrs['style'], class_menu_itens))
            name_title = next(iter(list(filter(lambda x: menu_name == x.text, menu_titles))), None)
            text_name_title = name_title.string


        while ((time.time() < endtime) and re.sub(regex, '',text_name_title) != menu_option):
            name_title = name_title.nextSibling
            if self.webapp_shadowroot():
                text_name_title = name_title.get('caption')
            else:
                text_name_title = name_title.string

        self.click(self.soup_to_selenium(name_title))

        return

    def img_src_filtered(self, img_soup):

        """
        [Internal]
        Return an image source filtered.
        """

        img_src_string = self.soup_to_selenium(img_soup).get_attribute("src")
        return next(iter(re.findall(r'[\w\_\-]+\.', img_src_string)), None).replace('.','')

    def try_element_to_be_clickable(self, element):
        """
        Try excpected condition element_to_be_clickable by XPATH or ID
        """
        try:
            self.wait_until_to(expected_condition="element_to_be_clickable", element = element, locator = By.XPATH)
        except:
            if 'id' in element.find_parent('div').attrs:
                self.wait_until_to(expected_condition="element_to_be_clickable", element = element.find_previous("div").attrs['id'], locator = By.ID )
            else:
                pass

    def open_csv(self, csv_file, delimiter, column, header, filter_column, filter_value):
        """
        Returns a dictionary when the file has a header in another way returns a list
        The folder must be entered in the CSVPath parameter in the config.json. Ex:

        .. note::
            This method return data as a string if necessary use some method to convert data like int().

        >>> config.json
        >>> CSVPath : "C:\\temp"

        :param csv_file: .csv file name
        :type csv_file: str
        :param delimiter: Delimiter option such like ';' or ',' or '|'
        :type delimiter: str
        :param column: To files with Header is possible return only a column by header name or Int value for no header files
        :type column: str
        :param header: Indicate with the file contains a Header or not default is Header None
        :type header: bool
        :param filter_column: Is possible to filter a specific value by column and value content, if value is int starts with number 1
        :type filter_column: str or int
        :param filter_value: Value used in pair with filter_column parameter
        :type filter_value: str

        >>> # Call the method:
        >>> file_csv = test_helper.OpenCSV(delimiter=";", csv_file="no_header.csv")

        >>> file_csv_no_header_column = self.oHelper.OpenCSV(column=0, delimiter=";", csv_file="no_header_column.csv")

        >>> file_csv_column = self.oHelper.OpenCSV(column='CAMPO', delimiter=";", csv_file="header_column.csv", header=True)

        >>> file_csv_pipe = self.oHelper.OpenCSV(delimiter="|", csv_file="pipe_no_header.csv")

        >>> file_csv_header = self.oHelper.OpenCSV(delimiter=";", csv_file="header.csv", header=True)

        >>> file_csv_header_column = self.oHelper.OpenCSV(delimiter=";", csv_file="header.csv", header=True)

        >>> file_csv_header_pipe = self.oHelper.OpenCSV(delimiter="|", csv_file="pipe_header.csv", header=True)

        >>> file_csv_header_filter = self.oHelper.OpenCSV(delimiter=";", csv_file="header.csv", header=True, filter_column='CAMPO', filter_value='A00_FILIAL')

        >>> file_csv _no_header_filter = self.oHelper.OpenCSV(delimiter=";", csv_file="no_header.csv", filter_column=0, filter_value='A00_FILIAL')
        """

        has_header = 'infer' if header else None

        if self.config.csv_path:
            data = pd.read_csv(self.replace_slash(f"{self.config.csv_path}\\{csv_file}"), sep=delimiter, encoding='latin-1', on_bad_lines="error", header=has_header, index_col=False, dtype=str)
            df = pd.DataFrame(data)
            df = df.dropna(axis=1, how='all')

            filter_column_user = filter_column

            if filter_column and filter_value:
                if isinstance(filter_column, int):
                    filter_column_user = filter_column - 1
                df = self.filter_dataframe(df, filter_column_user, filter_value)
            elif (filter_column and not filter_value) or (filter_value and not filter_column):
                logger().warning('WARNING: filter_column and filter_value is necessary to filter rows by column content. Data wasn\'t filtered')

            return self.return_data(df, has_header, column)
        else:
            self.log_error("CSV Path wasn't found, please check 'CSVPath' key in the config.json.")

    def filter_dataframe(self, df, column, value):
        """
        [Internal]
        """
        return df[df[column] == value]

    def return_data(self, df, has_header, column):
        """
        [Internal]
        """
        if has_header == 'infer':
            return df[column].to_dict() if column else df.to_dict()
        else:
            return df[column].values.tolist() if isinstance(column, int) else df.values.tolist()

    def open_url_coverage(self, url='', initial_program='', environment=''):
        """
        [Internal]
        Open a webapp url with line parameters
        :param url: server url.
        :type url: str
        :param initial_program: program name.
        :type initial_program: str
        :param environment: environment server.
        :type environment: str
        Usage:
        >>> # Call the method:
        >>> self.open_url_coverage(url=self.config.url, initial_program=initial_program, environment=self.config.environment)
        """
        self.driver_get(url=f"{url}/?StartProg=CASIGAADV&A={initial_program}&Env={environment}")

    def returns_printable_string(self, string):
        """
        Returns a string only is printable characters
        [Internal]
        :param string: string value
        :type string: str
        """
        return "".join(list(filter(lambda x: x.isprintable(), string)))

    def get_config_value(self, json_key):
        """

        :param json_key: Json Key in config.json
        :type json_key: str
        :return: Json Key item in config.json
        """
        json_key = json_key.lower()

        config_dict = dict((k.lower(), v) for k, v in self.config.json_data.items())

        if list(filter(lambda x: json_key in x, config_dict.keys())):
            return config_dict[json_key]
        else:
            self.log_error("Doesn't contain that key in json object")

    def send_action(self, action = None, element = None, value = None, right_click=False, click_type=None, wait_change=True, timeout=None):
        """

        Sends an action to element and compare it object state change.

        :param action: selenium function as a reference like click, actionchains or send_keys.
        :param element: selenium element as a reference
        :param value: send keys value
        :param right_click: True if you want a right click
        :param click_type: ClickType enum. 1-3 types- **Default:** None
        :type click_type: int
        :param timeout: Optional upper bound (in seconds) for the internal retry loop.
                        When ``None`` (default) the full ``self.config.time_out`` is used,
                        preserving the original behavior. Callers such as ``SetButton`` pass
                        a bounded value so control returns to their own retry/recapture loop
                        instead of blocking here for the entire ``time_out``.
        :type timeout: float
        :return: True if there was a change in the object
        """

        self.wait_blocker()

        twebview = True if self.config.poui_login else False

        soup_before_event = self.get_current_DOM(twebview=twebview)
        soup_after_event = soup_before_event

        shadow_roots_before = self.get_shadow_roots_content()
        shadow_roots_after = shadow_roots_before

        parent_classes_before = self.get_active_parent_class(element)
        parent_classes_after = parent_classes_before

        classes_before = self.get_selenium_attribute(element(), 'class') if element else ''
        classes_after = classes_before

        check_changed = lambda: ((soup_before_event != soup_after_event) or \
                                 (sorted(shadow_roots_before) != sorted(shadow_roots_after)) or \
                                 (parent_classes_before != parent_classes_after) or \
                                 (classes_before != classes_after))
        
        string_debug = lambda: f"Results send_action check: " + \
                               f"soup = {soup_before_event != soup_after_event} | " + \
                               f'shadow_roots: {sorted(shadow_roots_before) != sorted(shadow_roots_after)} | ' + \
                               f'parent_classes: {parent_classes_before != parent_classes_after} | ' + \
                               f'classes: {classes_before != classes_after}'

        self.wait_blocker()

        soup_select = None

        main_click_type = click_type

        click_type = 1 if not main_click_type else click_type

        action_timeout = timeout if timeout is not None else self.config.time_out
        endtime = time.time() + action_timeout
        try:
            while ((time.time() < endtime) and not check_changed()):
                logger().debug(f"Trying to send action")

                if right_click:
                    soup_select = self.get_soup_select(".tmenupopupitem, wa-menu-popup-item")
                    if not soup_select:
                        action(element(), right_click=right_click)
                        self.wait_blocker()
                elif value:
                    action(element(), value)
                elif element:
                    self.set_element_focus(element())
                    action(click_type=enum.ClickType(click_type), element=element())
                elif action:
                    action()

                time.sleep(1)

                if soup_select:
                    soup_after_event = soup_select
                elif soup_select == []:
                    soup_after_event = soup_before_event
                else:
                    soup_after_event = self.get_current_DOM(twebview=twebview)

                shadow_roots_after = self.get_shadow_roots_content()
                parent_classes_after = self.get_active_parent_class(element)

                if element:
                    classes_after = self.get_selenium_attribute(element(), 'class')

                click_type = click_type+1 if not main_click_type else click_type

                if click_type > 3:
                    click_type = 1

                if not wait_change:
                    return True

        except Exception as e:
            if self.config.smart_test or self.config.debug_log:
                logger().debug(f"Warning Exception send_action {str(e)}")
            return False

        if self.config.smart_test or self.config.debug_log:
            logger().debug(string_debug())
        
        return check_changed()

    def get_selenium_attribute(self, element, attribute):
        try:
            return element.get_attribute(attribute)
        except StaleElementReferenceException:
            return None

    def get_shadow_roots_content(self):
        """
        [Internal]
        Captures the innerHTML content of shadow roots from specific elements (wa-tab-page).
        Returns a list of innerHTML strings for comparison.
        Cleans special characters (line breaks, tabs, carriage returns) and multiple spaces in Python.
        """
        try:
            shadow_contents = []
            term = self.grid_selectors["new_web_app"]
            
            elements = self.driver.find_elements(By.CSS_SELECTOR, term)

            script = """
            if (arguments[0].shadowRoot) {
                return arguments[0].shadowRoot.innerHTML;
            }
            return null;
            """
            
            # Check each element individually
            for element in elements:
                try:
                    content = self.driver.execute_script(script, element)
                    if content and self.element_is_displayed(element):
                        # Clean content
                        cleaned_content = content.replace('\n', '').replace('\t', '').replace('\r', '').replace('<!---->', '')
                        cleaned_content = re.sub(r'\s+', ' ', cleaned_content).strip()
                        shadow_contents.append(cleaned_content)
                except:
                    continue
            
            return shadow_contents
        except Exception as e:
            if self.config.smart_test or self.config.debug_log:
                logger().debug(f"Warning Exception get_shadow_roots_content {str(e)}")
            return []

    def get_active_parent_class(self, element=None):
        """
        Returns class list of an element's parent
        """
        try:
            if element:
                parent_sl = element().parent.switch_to.active_element
                if parent_sl:
                    sl_classes = list(map(lambda x: x.get_attribute('class'), self.execute_js_selector('div', parent_sl))) if self.execute_js_selector('div', parent_sl) else None
                    return sl_classes
            return
        except Exception as e:
            if self.config.smart_test or self.config.debug_log:
                logger().exception(f"Warning Exception get_active_parent_class: {str(e)}")

    def get_active_children_classes(self, element=None):
        """
        Returns class list of all descendants of an element
        """
        try:
            if element:
                from selenium.webdriver.common.by import By
                descendants = element().find_elements(By.XPATH, ".//*")
                classes_list = []
                for descendant in descendants:
                    try:
                        class_attr = descendant.get_attribute('class')
                        if class_attr:
                            classes_list.append(class_attr)
                    except StaleElementReferenceException:
                        continue
                return classes_list
            return []
        except Exception as e:
            if self.config.smart_test or self.config.debug_log:
                logger().debug(f"Warning Exception get_active_children_classes {str(e)}")
            return []
        
    def image_compare(self, img1, img2):
        """
        Returns differences between 2 images in Gray Scale.

        :param img1: cv2 object.
        :param img2: cv2 object
        :return: Mean Squared Error (Matching error) between the images.
        """
        h, w = img1.shape
        diff = cv2.subtract(img1, img2)
        err = nump.sum(diff**2)
        mse = err/(float(h*w))
        return mse, diff





    def check_mot_exec(self):
        """
        Check MotExec key content

        :return:
        """
        m = re.match(pattern='((^TIR$)|(^TIR_))', string=self.config.issue)
        if m:
            self.driver.close()
            self.assertTrue(False, f'Current "MotExec" are using a reserved word: "{m.group(0)}", please check "config.json" key and execute again.')

    def report_comparison(self, base_file="", current_file=""):
        """

        Compare two reports files and if exists show the difference between then if exists.

        .. warning::
            Important to use BaseLine_Spool key in config.json to work appropriately. Baseline_Spool is the path of report spool in yout environment

        .. warning::
            Some words are changed to this pattern below:

            'Emissão: 01-01-2015'
            'Emision: 01-01-2015'
            'DT.Ref.: 01-01-2015'
            'Fc.Ref.: 01-01-2015'
            'Hora...: 00:00:00'
            'Hora Término: 00:00:00'
            '/' to '@'

            Only .xml

            'encoding=""'
            '"DateTime">2015-01-01T00:00:00'
            'ss:Width="100"'

        :param base_file: Base file that reflects the expected. If doesn't exist make a copy of auto and then rename to base
        :param current_file: Current file recently impressed, this file is use to generate file_auto automatically.
        :return: None

        >>> # File example:
        >>> # acda080rbase.##r
        >>> # acda080rauto.##r
        >>> # Calling the method:
        >>> self.oHelper.ReportComparison(base_file="acda080rbase.##r", current_file="acda080rauto.##r")
        """

        message = ""

        if not self.config.baseline_spool:
            self.log_error("No path in BaseLine_Spool in config.json! Please make sure to put a valid path in this key")

        if not current_file:
            self.log_error("Report current file not found! Please inform a valid file")
        else:
            auto_file = self.create_auto_file(current_file)
            logger().warning(
                self.replace_slash(f'We created a "auto" based in current file in "{self.config.baseline_spool}\\{current_file}". please, if you dont have a base file, make a copy of auto and rename to base then run again.'))
            self.check_file(base_file, current_file)

            with open(self.replace_slash(f'{self.config.baseline_spool}\\{base_file}')) as base_file:
                with open(auto_file) as auto_file:
                    for line_base_file, line_auto_file in zip(base_file, auto_file):
                        if line_base_file != line_auto_file:
                            logger().warning("Make sure you are comparing two treated files")
                            message = f'Base line content: "{line_base_file}" is different of Auto line content: "{line_auto_file}"'
                            self.errors.append(message)
                            break

    def create_auto_file(self, file=""):
        """

        :param file:
        :return:
        """

        file = re.sub('auto', '', file)

        file_extension = file[-4:].lower()

        full_path = self.replace_slash(f'{self.config.baseline_spool}\\{file}')

        auto_file_path = self.replace_slash(f'{self.config.baseline_spool}\\{next(iter(file.split(".")))}auto{file_extension}')

        if pathlib.Path(f'{auto_file_path}').exists():
            return auto_file_path

        with open(full_path) as file_obj:
            readlines = file_obj.readlines()

            for line in readlines:
                content = self.sub_string(line, file_extension)

                with open(
                            self.replace_slash(rf'{self.config.baseline_spool}\\{next(iter(file.split(".")))}auto{file_extension}'),
                            "a") as write_file:
                        write_file.write(content)

        logger().warning(
                f'Auto file created in: "{auto_file_path}"')

        return auto_file_path

    def sub_string(self, line, file_extension):
        """

        :param line:
        :param file_extension:
        :return:
        """

        if not file_extension == '.xml':

            emissao = re.search(r'('+self.language.issued+r': )(?:(\d{2}-\d{2}-\d{4}))', line)

            dtref = re.search(r'('+self.language.ref_dt+r': )(?:(\d{2}-\d{2}-\d{4}))', line)

            hora = re.search(r'('+self.language.time+r'\.\.\.: )(?:(\d{2}:\d{2}:\d{2}))', line)

            hora_termino = re.search(r'('+self.language.end_time+r': )(?:(\d{2}:\d{2}:\d{2}))', line)

            slash = re.search(r'(/)', line)

            if emissao:
                line = re.sub(emissao.group(0), self.language.issued+': 01-01-2015', line)
            if dtref:
                line = re.sub(dtref.group(0), self.language.ref_dt+': 01-01-2015', line)
            if hora:
                line = re.sub(hora.group(0), self.language.time+'...: 00:00:00', line)
            if hora_termino:
                line = re.sub(hora_termino.group(0), self.language.end_time+': 00:00:00', line)
            if slash:
                line = re.sub(slash.group(0), '@', line)

        else:

            encoding = re.search(r'(encoding=)(?:("UTF-8")|(""))', line)

            datetime = re.search(r'("DateTime">)(?:(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}))', line)

            width = re.search(r'(ss:Width=)"(?:(\d+))"', line)

            if encoding:
                line = re.sub(encoding.group(0), 'encoding=""', line)
            if datetime:
                line = re.sub(datetime.group(0), '"DateTime">2015-01-01T00:00:00', line)
            if width:
                line = re.sub(width.group(0), 'ss:Width="100"', line)

        return line

    def check_file(self, base_file="", current_file=""):
        """

        :param base_file:
        :param current_file:
        :return:
        """

        if not base_file:
            base_file = None

        if not pathlib.Path(self.replace_slash(f'{self.config.baseline_spool}\\{base_file}')).exists():
            self.log_error("Base file doesn't exist! Please confirm the file name and path. Now you can use auto file to rename to base.")

        if not pathlib.Path(self.replace_slash(f'{self.config.baseline_spool}\\{current_file}')).exists():
            self.log_error("Current file doesn't exist! Please confirm the file name and path.")

    def set_multilanguage(self):

        if self.config.poui_login:

            po_select = None

            endtime = time.time() + self.config.time_out
            while time.time() < endtime and not po_select:

                soup = lambda: self.get_current_DOM(twebview=True)
                po_select = next(iter(soup().select(".po-select-container")), None)

                if po_select:
                    span_label = lambda: next(iter(po_select.select('span')), None)
                    language = self.return_select_language()
                    endtime = time.time() + self.config.time_out
                    while time.time() < endtime and not span_label().text.lower() in language:
                        self.set_language_poui(language, po_select)

                else:
                    po_select = next(iter(soup().select("po-select")), None)

                    if po_select:
                        po_select_object = po_select.select('select')[0]

                        success = False
                        endtime = time.time() + self.config.time_out
                        while time.time() < endtime and not success:

                            languages = self.return_select_language()

                            for language in languages:
                                self.select_combo(po_select_object, language, index=True, shadow_root=False)
                                combo = self.return_combo_object(po_select_object, shadow_root=False)
                                text = combo.all_selected_options[0].text.lower()

                                if text == language:
                                    success = True
                                    break

        elif self.webapp_shadowroot():
            if self.element_exists(term='.dict-tcombobox', scrap_type=enum.ScrapType.CSS_SELECTOR,
                                   main_container="body",
                                   check_error=False):
                tcombobox = next(iter(self.web_scrap(term='.dict-tcombobox', scrap_type=enum.ScrapType.CSS_SELECTOR,
                                                     main_container='body')))
                selects = tcombobox
                languages = self.return_select_language()

                if languages:
                    for language in languages:
                        self.select_combo(selects, language, index=True)

        elif self.element_exists(term='.tcombobox', scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body",
                                 check_error=False):

            tcombobox = next(
                iter(self.web_scrap(term='.tcombobox', scrap_type=enum.ScrapType.CSS_SELECTOR, main_container='body')))
            selects = next(iter(tcombobox.select('select')))

            language = self.return_select_language()

            if language:
                self.select_combo(selects, language, index=True)

    def set_language_poui(self, language, container):

        icon = next(iter(list(filter(lambda x: "class" in x.attrs, container.select('span')))), None)
        if icon:
            icon_element = self.soup_to_selenium(icon)
            icon_element.click()

            container_ul = next(iter(container.select('ul')), None)
            if container_ul:
                item = next(iter(list(filter(lambda x: x.text.lower() in language, container_ul.select('li')))), None)
                element = self.soup_to_selenium(item)
                element.click()

    def return_select_language(self):

        language = None

        config_language = None

        config_language = self.config.language.lower().strip()

        if config_language == 'pt-br':
            language = ['português', 'portugués', 'portuguese']
        elif config_language == 'es-es':
            language = ['espanhol', 'español', 'spanish']
        elif config_language == 'en-us':
            language = ['inglês', 'inglés', 'english']
        elif config_language == 'ru-ru':
            language = ['русс.', 'русс.', 'русский']

        return language

    def get_grid_content(self, grid_number, grid_element):
        """
        [Internal]

        Returns the rows of the specified grid.

        :param grid_number: Index of the grid to retrieve. 0-based.
        :type grid_number: int
        :param grid_element: CSS selector string for the grid element type.
        :type grid_element: str

        :return: List of row elements in the grid.
        :rtype: list
        """

        grid_number -= 1 if grid_number > 0 else 0
        grid_list = []

        self.wait_element(self.grid_selectors['new_web_app']+f', {grid_element}',
                          scrap_type=enum.ScrapType.CSS_SELECTOR)
        grid = self.get_grid(grid_number, grid_element)

        if grid:
            if self.webapp_shadowroot():
                return self.execute_js_selector('tbody tr', self.soup_to_selenium(grid))
            else:
                return grid.select('tbody tr')


    def LengthGridLines(self, grid):
        """
        [Internal]

        Returns the number of rows in the given grid.

        :param grid: List of grid row elements.
        :type grid: list

        :return: Number of rows in the grid.
        :rtype: int
        """

        return len(grid)

    def find_child_element(self, term, element):
        """
        Waits and find for shadow elements in a beautiful soup object and returns a list of elements found

        >>> # Calling the method:
        >>> find_element(".dict-tmenuitem", bs4_element)
        """
        elements = []

        endtime = time.time() + self.config.time_out
        while not elements and time.time() < endtime:
            try:
                element_dom = self.soup_to_selenium(self.get_current_DOM()) if not element else self.soup_to_selenium(element)
                elements = self.driver.execute_script(f"return arguments[0].shadowRoot.querySelectorAll('{term}')", element_dom)
                elements = list(filter(lambda x: EC.element_to_be_clickable(x), elements))
            except:
                elements = self.driver.execute_script(f"return arguments[0].shadowRoot.querySelectorAll('{term}')", element)
                elements = list(filter(lambda x: EC.element_to_be_clickable(x), elements))
        if elements:
            return elements
        else:
            message = "Couldn't find child element."
            self.log_error(message)
            raise ValueError(message)


    def execute_js_selector(self, term, objects, get_all=True, shadow_root=True):
        """
        Execute a javascript selector in a selenium object and return the element or elements found

        :param term: Css selector
        :param objects: Selenium object
        :param get_all: True if you want all elements found or False if you want only the first element found
        :param shadow_root: True if the element is in a shadow root 
        :return: Selenium object or list of selenium objects
        """

        elements = None
        selector_prefix = "arguments[0].shadowRoot." if shadow_root else "arguments[0]."

        if get_all:
            script = f"return {selector_prefix}querySelectorAll('{term}')"
        else:
            script = f"return {selector_prefix}querySelector('{term}')"

        try:
            elements = self.driver.execute_script(script, objects)
        except:
            pass
            
        return elements if elements else None

    def return_soup_by_selenium(self, elements, term, selectors):
        """

        :param elements:
        :param term:
        :return:
        """

        element_list = []

        for element in elements:
            shadow_root = next(iter(self.execute_js_selector(selectors, self.soup_to_selenium(element))), None)

            if shadow_root:
                if term.lower().strip() == shadow_root.text.lower().strip():
                    element_list.append(element)

        return element_list

    def check_dmp_file(self):
        """
        [Internal]
        """

        source_path = self.config.appserver_folder
        destination_path = self.config.destination_folder

        files = glob.glob(str(pathlib.Path(source_path, "*.dmp")))

        if files:
            for file in files:
                if file and self.current_test_suite not in self.test_suite:
                    logger().debug(f'.dmp file found: "{file}" in "{source_path}" moving to: "{destination_path}"')
                    shutil.move(file, destination_path)
                    self.test_suite.append(self.log.get_file_name('testsuite'))

    def restart_browser(self):
        """
        [Internal]
        """

        logger().info("Closing the Browser")
        self.driver.close()
        # self.close_process()
        logger().info("Starting the Browser")
        self.Start()

        try:
            line_parameters_url = f"{self.config.url}/?StartProg={self.config.initial_program}&Env={self.config.environment}"
            logger().debug(f"Get url with line parameters: {line_parameters_url}")
            self.get_url(line_parameters_url)
        except:
            pass

        time.sleep(10)

        logger().debug(f"Get url {self.config.url}")
        self.get_url()

    def close_process(self):
        """
        [Internal]
        """
        logger().debug('Closing process')
        try:
            if self.config.smart_test:
                os.system("taskkill /f /im firefox.exe")
            else:
                self.driver.quit()
            os.system("taskkill /f /im geckodriver.exe")
        except Exception as e:
            logger().debug(f'Close process error: {str(e)}')


    def GetLineNumber(self, values=[], columns=[], grid_number=0):
        """
        [Internal]

        Returns the zero-based index of the first grid row where all specified column values match.

        :param values: List of expected values in the respective columns.
        :type values: list
        :param columns: List of column names used as reference for matching.
        :type columns: list
        :param grid_number: Index of the grid to use when multiple grids are on screen. - **Default:** 0
        :type grid_number: int

        :return: Zero-based row index of the matching row, or None if not found.
        :rtype: int or None
        """

        grid_number = grid_number-1 if grid_number > 0 else 0

        self.wait_blocker()

        if columns and len(columns) != len(values):
            self.log_error('Number of Values divergent from columns!')
            return

        success = False
        endtime = time.time() + self.config.time_out
        while(time.time() < endtime):

            containers = self.web_scrap(term=".tmodaldialog, wa-dialog", scrap_type=enum.ScrapType.CSS_SELECTOR, main_container="body")
            container = next(iter(self.zindex_sort(containers, True)), None)

            if container:
                grid_term = self.grid_selectors['new_web_app']

                grids = container.select(grid_term)

                if grids:
                    grids = self.filter_active_tabs(grids)
                    grids = self.filter_displayed_elements(grids)

            if grids:
                headers = self.get_headers_from_grids(grids)
                values = list(map(lambda x: x.lower().strip() , values))
                columns_numbers = []

                if columns:
                    columns = list(map(lambda x: x.lower().strip(), columns))
                    difference = list(filter(lambda x: x not in list(headers[grid_number].keys()), columns))
                    columns_numbers = list(map(lambda x: headers[grid_number][x], columns))

                    if difference:
                        self.log_error(f"There's no have {difference} in the grid")
                        return

                if grid_number > len(grids):
                    self.log_error(self.language.messages.grid_number_error)

                grid = self.soup_to_selenium(grids[grid_number])
                rows = self.execute_js_selector('tbody tr', grid)

            if rows:
                for row in rows:
                    row_columns = self.driver.execute_script("return arguments[0].querySelectorAll('td')", row )

                    if len(row_columns) < len(columns) or not row_columns:
                        self.log_error(f"There are not number of columns present in the grid")
                        return

                    filtered_columns = [row_columns[x] for x in columns_numbers] if columns_numbers else row_columns
                    if filtered_columns:
                        if columns:
                            filtered_cells = list(filter(lambda x: x[1].text.lower().strip() == values[x[0]], enumerate(filtered_columns)))
                        else:
                            filtered_cells = list(filter(lambda x: x[1].text.lower().strip() in values, enumerate(filtered_columns)))
                        if len(filtered_cells) == len(values):
                            return rows.index(row)


    def AddProcedure(self, procedure, group):
        """
        Install/Uninstall a procedure in CFG to be set by SetProcedures method.

        :param procedure: The procedure code to be clicked in the edit screen.
        :type procedure: str
        :param group: The group name.
        :type group: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.AddProcedure("01", "T1")
        """

        logger().info(f"AddProcedure: {procedure}")

        endtime = time.time() + self.config.time_out
        halftime = ((endtime - time.time()) / 2)

        self.procedures.append([procedure.strip(), group])


    def SetProcedures(self, is_procedure_install=True):
        """
        Sets the procedures in CFG screen. The procedures must be passed with calls for **AddProcedure** method.

        Usage:

        :param is_procedure_install: If True will install the procedure.
        :type branch: str

        >>> # Adding procedures:
        >>> oHelper.AddProcedure("19", "T1")
        >>> # Calling the method:
        >>> oHelper.SetProcedures(is_procedure_install=True)
        """

        self.procedure_screen(is_procedure_install)

    def procedure_screen(self, is_procedure_install):
        """
        [Internal]

        Internal method of SetProcedures. Navigates to CFG screen and installs or uninstalls the procedures in the queue.

        :param is_procedure_install: If True, installs the procedure. If False, uninstalls it.
        :type is_procedure_install: bool

        Usage:

        >>> # Calling the method:
        >>> self.procedure_screen(is_procedure_install=True)
        """
        procedure_codes = []
        procedure_groups = []
        exception = None
        stack = None
        success = False

        procedure_install = self.language.procedure_install 
        procedure_uninstall = self.language.procedure_uninstall 

        self.tmenu_screen = self.check_tmenu_screen()

        try:
            self.driver_refresh()
        except Exception as error:
            exception = error

        if not exception:
            if self.config.browser.lower() == "chrome":
                try:
                    self.wait_until_to( expected_condition = "alert_is_present" )
                    self.driver.switch_to_alert().accept()
                except:
                    pass

            self.Setup("SIGACFG", self.config.date, self.config.group, self.config.branch, self.config.module, save_input=False)
            from tir.technologies.core.events import emit
            emit('route.set_lateral_menu', self.config.procedure_menu if self.config.procedure_menu else self.language.procedure_menu, save_input=False)

            self.wait_element(term=".ttoolbar, wa-toolbar, wa-panel, wa-tgrid", scrap_type=enum.ScrapType.CSS_SELECTOR)
            
            endtime = time.time() + self.config.time_out

            while(time.time() < endtime and not success):

                for procedure in self.procedures:
                    container = self.get_current_container()
                    procedure_codes.append(procedure[0])
                    procedure_groups.append(procedure[1])

                procedure_codes = list(set(procedure_codes))
                procedure_groups = list(set(procedure_groups))

                for group in procedure_groups:
                    self.ClickBox(self.language.code, group)
                    time.sleep(2)
                    ActionChains(self.driver).key_down(Keys.HOME).perform()

                for code in procedure_codes:
                    self.ClickBox(self.language.code, code, grid_number=2)
                    time.sleep(2)
                    ActionChains(self.driver).key_down(Keys.HOME).perform()

                procedure_buttons = container.select('wa-button')

                if is_procedure_install:
                    procedure_install_button = list(filter(lambda x: x.get("title") == procedure_install, procedure_buttons))[0]
                    self.click(self.soup_to_selenium(procedure_install_button))         
                else:
                    procedure_uninstall_button = list(filter(lambda x: x.get("title") == procedure_uninstall, procedure_buttons))[0]
                    self.click(self.soup_to_selenium(procedure_uninstall_button))

                self.SetButton(self.language.yes)            

                container = self.get_current_container()
                procedure_success = list(filter(lambda x: self.language.success in x.get("caption"), container.select("wa-text-view")))                            
                if procedure_success:
                    number_proc_success = procedure_success[0].get("caption").split(":")[1].strip()
                    if int(number_proc_success) == len(procedure_codes):
                        success = True
                        self.SetButton(self.language.close)
                            
            self.procedures = []
            time.sleep(1)

            if self.config.coverage:
                self.driver_refresh()
            else:
                self.Finish()

            self.Setup(self.config.initial_program, self.config.date, self.config.group, self.config.branch, self.config.module, save_input=not self.config.autostart)

            if not self.tmenu_screen:
                from tir.technologies.core.events import emit
                if ">" in self.config.routine:
                    emit('route.set_lateral_menu', self.config.routine, save_input=False)
                else:
                    emit('route.program', self.config.routine, self.config.routine_module)
        else:
            stack = next(iter(list(map(lambda x: x.function, filter(lambda x: re.search('tearDownClass', x.function), inspect.stack())))), None)
            if(stack and not stack.lower()  == "teardownclass"):
                self.restart_counter += 1
                self.log_error(f"Wasn't possible execute parameter_screen() method Exception: {exception}")


    def SetCalendar(self, day='', month='', year='', position=0):
        """
        Set date on Calendar without input field.

        :param day: Desired day to set.
        :type day: str
        :param month: Desired month to set.
        :type month: str
        :param year: Desired year to set.
        :type year: str
        :param position: Position of the calendar element when multiple calendars are present. - **Default:** 0
        :type position: int
        """

        logger().info('Setting date on calendar')

        self.wait_blocker()
        success = False

        self.wait_element(term=".dict-mscalend", scrap_type=enum.ScrapType.CSS_SELECTOR)

        endtime = time.time() + self.config.time_out/2
        while time.time() < endtime and not success:
            calendar = self.web_scrap(term=".dict-mscalend", scrap_type=enum.ScrapType.CSS_SELECTOR)
            if calendar:
                calendar = calendar[position]
                elem_calendar = self.soup_to_selenium(calendar)
                # setting year proccess
                if year:
                    year_header = next(iter(self.execute_js_selector('wa-datepicker-year', elem_calendar)))
                    year_select = next(iter(self.execute_js_selector('select', year_header)))
                    year_interface = lambda: self.return_selected_combo_value(year_select, locator=True)
                    self.select_combo(year_select, year, index=True, locator=True)
                # setting month proccess
                if month:
                    if int(month) >= 1 and int(month) <= 12:
                        month = int(month) - 1
                        month_header = next(iter(self.execute_js_selector('wa-datepicker-month', elem_calendar)))
                        month_select = next(iter(self.execute_js_selector('select', month_header)))
                        month_combo = self.return_combo_object(month_select, locator=True)
                        month_combo.select_by_index(str(month))
                    else:
                        return self.log_error(f"Month {month} doesn't exist")
                # setting day proccess
                if day:
                    days_body = next(iter(self.execute_js_selector('wa-datepicker-body', elem_calendar)))
                    days_elements = self.execute_js_selector('wa-datepicker-day', days_body)
                    filtered_day = next(iter(list(filter(lambda x: x.get_attribute('day') == day, days_elements))),None)
                    if filtered_day:
                        click_try = time.time() + 20
                        day_selected = lambda: True if filtered_day.get_attribute(
                            'selected') else False
                        while not day_selected() and time.time() < click_try:
                            self.click(filtered_day)
                        if filtered_day and month_combo and year_interface():
                            success = filtered_day.get_attribute('day') == day and month_combo.options.index(month_combo.first_selected_option) == month and year_interface() == year

    def check_release_newlog(self):
        return self.log.release and self.config.new_log

    def log_error_newlog(self):
        self.log_error('Please check config.json key "Release".It is necessary to generate the log on the dashboard. ex: "Release": "12.1.2310" ')


    def set_schedule(self, schedule_status):
        """
        [Internal]

        Accesses Schedule settings in CFG and starts or stops all schedule services.

        :param schedule_status: If True, starts all services. If False, stops all services.
        :type schedule_status: bool
        """

        exception = None
        service_status = False
        schedule_run = 'Iniciar Todos Serviços' if schedule_status else 'Parar Todos Serviços'
        service_curr_status = 'Iniciado' if schedule_status else 'Parado'
        self.tmenu_screen = self.check_tmenu_screen()

        try:
            self.driver_refresh()
        except Exception as error:
            exception = error

        if not exception:
            if self.config.browser.lower() == "chrome":
                try:
                    self.wait_until_to( expected_condition = "alert_is_present" )
                    self.driver.switch_to_alert().accept()
                except:
                    pass

            #Access Schedule environment
            self.Setup("SIGACFG", self.config.date, self.config.group, self.config.branch, self.config.module, save_input=False)
            from tir.technologies.core.events import emit
            emit('route.set_lateral_menu', self.language.schedule_menu, save_input=False)

            #Wait show grid
            self.wait_element_timeout(term=self.grid_selectors["new_web_app"], scrap_type=enum.ScrapType.CSS_SELECTOR,
                                      timeout= self.config.time_out/2,
                                      main_container='body')

            endtime = time.time() + self.config.time_out/2
            while time.time() < endtime and not service_status:
                grid_rows = self.get_grid_content(0, self.grid_selectors["new_web_app"])
                if grid_rows:
                    stoped_itens = list(filter(lambda x: not service_curr_status in x.text, grid_rows))
                    if stoped_itens:
                        self.ClickIcon(schedule_run)
                    self.ClickIcon('Atualizar')
                    service_changed = list(filter(lambda x: service_curr_status in x.text, grid_rows))
                    if service_changed:
                        service_status = True

            logger().info(f"Schedule: {service_curr_status}")
            if not service_status:
                self.log_error("Schedule culdn't start")

            self.driver_get(url=self.config.url)
            self.Setup(self.config.initial_program, self.config.date, self.config.group,
                       self.config.branch, self.config.module, save_input=not self.config.autostart)

            if not self.tmenu_screen:
                from tir.technologies.core.events import emit
                if ">" in self.config.routine:
                    emit('route.set_lateral_menu', self.config.routine, save_input=False)
                else:
                    emit('route.set_program', self.config.routine)

            self.tmenu_screen = None


    def get_container_selector(self, selector, select_all=True):
        """
        [Internal]

        Retrieves elements from the current container using a CSS selector with retry logic.

        Attempts to retrieve the current container with a timeout, retrying every second.
        If the container is not found after timeout, logs an error and attempts selection anyway.

        :param selector: CSS selector to query within the container.
        :type selector: str
        :param select_all: If True, returns a list of all matching elements; if False, returns only the first match. - **Default:** True
        :type select_all: bool
        :return: A list of matching elements if select_all is True, or the first matching element if select_all is False.
        :rtype: list or BeautifulSoup element
        """

        container = None

        endtime = time.time() + self.config.time_out / 2
        while time.time() < endtime and not container:
            logger().debug('Looking for container')
            container = self.get_current_container()
            time.sleep(1)

        if not container:
            self.log_error("Container doesn''t found!")

        return container.select(selector) if select_all else container.select_one(selector)


    def query_execute(self, query, database_driver, dbq_oracle_server, database_server, database_port, database_name, database_user, database_password):
        """
        [Internal]

        Executes a SQL query against a database using the provided connection parameters.

        :param query: The SQL query string to execute.
        :type query: str
        :param database_driver: The database driver name (e.g., 'oracle', 'mssql').
        :type database_driver: str
        :param dbq_oracle_server: Oracle DBQ connection string (used only for Oracle).
        :type dbq_oracle_server: str
        :param database_server: Hostname or IP address of the database server.
        :type database_server: str
        :param database_port: Port number of the database server.
        :type database_port: int
        :param database_name: Name of the database.
        :type database_name: str
        :param database_user: Username for database authentication.
        :type database_user: str
        :param database_password: Password for database authentication.
        :type database_password: str

        :return: Query result set.
        """
        base_database = BaseDatabase()
        try:
            return base_database.query_execute(query, database_driver, dbq_oracle_server, database_server, database_port, database_name, database_user, database_password)
        except Exception as e:
            self.log_error(f"Error in query_execute: {str(e)}")


    def set_mock_route(self, route, sub_route, registry):
        """
        [Internal]

        Sets up the mock server route and optionally updates the endpoint keys in the appserver.ini file.

        :param route: The base route of the mock server.
        :type route: str
        :param sub_route: The sub-route to append to the base route.
        :type sub_route: str
        :param registry: If True, updates the registry endpoints in the appserver.ini file.
        :type registry: bool
        """
        self.mock_route = route + sub_route
        logger().info(f'"{self.mock_route}" route Was seted')

        if registry:
            if self.config.appserver_folder:
                config = configparser.ConfigParser()
                appserver_file = self.replace_slash(f'{self.config.appserver_folder}\\appserver.ini')

                try:
                    logger().info(f'Reading .ini file...')
                    config.read(appserver_file)

                    if config.has_section(self.config.environment):
                        registry_endpoints = {
                            "fw-tf-registry-endpoint": f"{self.get_route_mock()}/registry",
                            "fw-tf-rac-endpoint": f"{self.get_route_mock()}",
                            "fw-tf-platform-endpoint": f"{self.get_route_mock()}",
                        }

                        for key, value in registry_endpoints.items():
                            if config.has_option(self.config.environment, key):
                                if not self.mock_counter:
                                    if key == "fw-tf-registry-endpoint" and not self.registry_endpoint:
                                        self.registry_endpoint = config.get(self.config.environment, key)
                                    elif key == "fw-tf-rac-endpoint" and not self.rac_endpoint:
                                        self.rac_endpoint = config.get(self.config.environment, key)
                                    elif key == "fw-tf-platform-endpoint" and not self.platform_endpoint:
                                        self.platform_endpoint = config.get(self.config.environment, key)
                                config.set(self.config.environment, key, value)
                            else:
                                config.set(self.config.environment, key, value)

                        with open(appserver_file, "w", encoding="utf-8") as configfile:
                            config.write(configfile)
                            configfile.flush()
                            configfile.close()

                        self.mock_counter += 1

                        logger().info(f'Endpoints has been updated in .ini file!')
                except:
                    logger().info(f"it wasn't possible to read .ini file. Please Check it")


            else:
                logger().info(f"AppServerFolder key not defined. Please check config.json file")


    def get_route_mock(self):
        """
        [Internal]

        Returns the full mock server URL by combining the server address and the current mock route.

        :return: The full mock route URL.
        :rtype: str
        """
        url = self.config.server_mock + self.mock_route
        return re.sub(r'(?<!:)//+', '/', url)


    def rest_resgistry(self):
        """
        [Internal]

        Restores the original registry endpoint keys in the appserver.ini file after a mock session.
        """

        if self.platform_endpoint:
            registry_endpoints = {
                "fw-tf-registry-endpoint": f"{self.registry_endpoint}",
                "fw-tf-rac-endpoint": f"{self.rac_endpoint}",
                "fw-tf-platform-endpoint": f"{self.platform_endpoint}",
            }

            config = configparser.ConfigParser()
            appserver_file = self.replace_slash(f'{self.config.appserver_folder}\\appserver.ini')

            config.read(appserver_file)

            for key, value in registry_endpoints.items():
                if config.has_option(self.config.environment, key):
                    config.set(self.config.environment, key, value)

            with open(appserver_file, "w") as configfile:
                config.write(configfile)
                configfile.close()

            logger().info(f'Endpoints has been restored in .ini file.')

    def get_ini_value(self, key, section, ini_path=""):
        """
        Get value from appserver.ini file.

        :param section: Name of the section in the .ini file.
        :param key: Key within the section.
        :param ini_path: Optional path to a specific .ini file.
        :return: Value of the key or None if not found.
        """

        if not ini_path:
            ini_path = self.replace_slash(f'{self.config.appserver_folder}\\appserver.ini')
        else:
            ini_path = self.replace_slash(f'{ini_path}\\appserver.ini')

        if not section:
            section = self.config.environment

        try:
            if not pathlib.Path(ini_path).exists():
                self.log_error(f'INI file not found in: {ini_path}')
                return None

            config = configparser.ConfigParser()
            config.read(ini_path, encoding="utf-8")

            # Adjust case-insensitive to section
            if not config.has_section(section):
                section_map = {s.lower(): s for s in config.sections()}
                real_section = section_map.get(section.lower())
                if real_section:
                    section = real_section
                else:
                    self.log_error(f'Section "{section}" not found in {ini_path}')
                    return None

            # key verification
            if not config.has_option(section, key):
                self.log_error(f'Key "{key}" not found in section "{section}" in {ini_path}')
                return None

            value = config.get(section, key)
            logger().debug(f'INI value retrieved: "{value}"')
            return value

        except Exception as e:
            self.log_error(f'Error reading INI "{ini_path}": {str(e)}')
            return None
