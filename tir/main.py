import os
from typing import List, Dict, Any, Union

from tir.technologies.webapp_internal import WebappInternal
from tir.technologies.apw_internal import ApwInternal
from tir.technologies.poui_internal import PouiInternal
from tir.technologies.core.config import ConfigLoader
from tir.technologies.core.base_database import BaseDatabase
from tir.technologies.core.router import Router

"""
This file must contain the definition of all User Classes.

These classes will contain only calls to the Internal classes.
"""

class Webapp():
    """
    Instantiates the Webapp automated interface testing class.

    :param config_path: The path to the config file. - **Default:** "" (empty string)
    :type config_path: str
    :param autostart: Sets whether TIR should open browser and execute from the start. - **Default:** True
    :type: bool
    """
    def __init__(self, config_path="", autostart=True):
        self.__webapp = WebappInternal(config_path, autostart)
        self.__router = Router(config_path, inst_webapp=self.__webapp)
        self.config = ConfigLoader()
        self.coverage = self.config.coverage
        self._subscribe_routes()

    def __getattribute__(self, name):
        attr = object.__getattribute__(self, name)

        if callable(attr) and not name.startswith('_'):
            preserve_methods = {'SearchBrowse', 'FilterBrowse', 'SetButton'}
            if name not in preserve_methods:
                try:
                    object.__getattribute__(self, 'config')._flag_is_new_browse = None
                except AttributeError:
                    pass

        return attr

    def _subscribe_routes(self):
        """Registra handlers do Router no event bus para roteamento.

        Mantém scripts existentes e evita acoplamento do Router no
        WebappInternal.
        """
        from tir.technologies.core.events import subscribe
        subscribe('route.program', self.__router.Program)
        subscribe('route.set_program', self.__router.set_program)
        subscribe('route.set_log_info', self.__router.set_log_info)
        subscribe('route.set_lateral_menu', self.__router.SetLateralMenu)
        
        subscribe('webapp.setup', self.__webapp.Setup)
        subscribe('webapp.log_error', self.__webapp.log_error)
        subscribe('webapp.set_button', self.__webapp.SetButton)
        subscribe('webapp.set_button_x', self.__webapp.set_button_x)

        subscribe('webapp.close_warning_screen_after_routine', self.__webapp.close_warning_screen_after_routine)
        subscribe('webapp.close_coin_screen_after_routine', self.__webapp.close_coin_screen_after_routine)
        subscribe('webapp.close_news_screen_after_routine', self.__webapp.close_news_screen_after_routine)
        subscribe('webapp.close_modal', self.__webapp.close_modal)

        subscribe('webapp.check_warning_screen', self.__webapp.check_warning_screen)
        subscribe('webapp.check_coin_screen', self.__webapp.check_coin_screen)
        subscribe('webapp.check_news_screen', self.__webapp.check_news_screen)
        subscribe('webapp.close_screen_before_menu', self.__webapp.close_screen_before_menu)

        subscribe('webapp.close_warning_screen', self.__webapp.close_warning_screen)
        subscribe('webapp.close_coin_screen', self.__webapp.close_coin_screen)
        subscribe('webapp.close_news_screen', self.__webapp.close_news_screen)

    def AddParameter(self, parameter, branch, portuguese_value="", english_value="", spanish_value=""):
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
        self.__webapp.AddParameter(parameter, branch, portuguese_value, english_value, spanish_value)

    def AssertFalse(self, expected=False, scritp_message=''):
        """
        Defines that the test case expects a False response to pass

        Usage:

        >>> #Instantiating the class
        >>> inst.oHelper = Webapp()
        >>> #Calling the method
        >>> inst.oHelper.AssertFalse()
        """
        self.__webapp.AssertFalse(expected, scritp_message)

    def AssertTrue(self, expected=True, scritp_message=''):
        """
        Defines that the test case expects a True response to pass

        Usage:

        >>> #Instantiating the class
        >>> inst.oHelper = Webapp()
        >>> #Calling the method
        >>> inst.oHelper.AssertTrue()
        """
        self.__webapp.AssertTrue(expected, scritp_message)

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
        self.__router.ChangeEnvironment(date, group, branch, module)

    def ChangeUser(self, user, password, initial_program = "", date='', group='99', branch='01', module=""):
        """
        Change the user.

        :param initial_program: The initial program to load. - **Default:** "" (previous initial_program)
        :type initial_program: str
        :param date: The date to fill on the environment screen. - **Default:** "" (previous date)
        :type date: str
        :param group: The group to fill on the environment screen. - **Default:** "previous date group"
        :type group: str
        :param branch: The branch to fill on the environment screen. - **Default:** "previous branch"
        :type branch: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.ChangeUser("userTest", "a", "SIGAFAT", "18/08/2018", "T1", "D MG 01 ")
        >>> #------------------------------------------------------------------------
        >>> # Calling the method:
        >>> oHelper.ChangeUser(user="user08", password="8" )
        >>> #------------------------------------------------------------------------
        """
        self.__webapp.ChangeUser(user, password, initial_program, date, group, branch, module=module)

    def CheckResult(self, field, user_value, grid=False, line=1, grid_number=1, name_attr=False, input_field=True, direction=None, grid_memo_field=False, position=1, ignore_case=True):
        """
        Checks if a field has the value the user expects.

        :param field: The field or label of a field that must be checked.
         If the field is a colored status (without name) you must set it empty
         ex: CheckResult(field="", user_value="Red", grid=True, position=1)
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
        :param input_field: False if the desired field is not an input type .
        :type input_field: bool
        :param direction: Desired direction to search for the element, currently accepts right and down.
        :type direction: str
        :param grid_memo_field: Boolean if this is a memo grid field. - **Default:** False
        :type grid_memo_field: bool
        :param position: Position which duplicated element is located. - **Default:** 1
        :type position: int
        :param ignore_case: Boolean if case should be ignored or not - **Default:** True
        :type ignore_case: Boolean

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
        self.__webapp.CheckResult(field, user_value, grid, line, grid_number, name_attr, input_field, direction, grid_memo_field, position, ignore_case)

    def CheckView(self, text, element_type="help"):
        """
        Checks if a certain text is present in the screen at the time and takes an action.

        "help" - closes element.

        :param text: Text to be checked.
        :type text: str
        :param element_type: Type of element. - **Default:** "help"
        :type element_type: str

        Usage:

        >>> # Calling the method.
        >>> oHelper.CheckView("Processing")
        """
        self.__webapp.CheckView(text, element_type)

    def ClickBox(self, fields, contents_list="", select_all=False, grid_number=1, itens=False):
        """
        Clicks on Checkbox elements of a grid.

        :param field: Comma divided string with values that must be checked, combine with content_list.
        :type field: str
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
        self.__webapp.ClickBox(fields, contents_list, select_all, grid_number, itens)

    def ClickFolder(self, item, position=1):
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
        self.__webapp.ClickFolder(item, position)

    def ClickGridCell(self, column, row=1, grid_number=1):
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
        self.__webapp.ClickGridCell(column, row, grid_number)

    def ClickGridHeader( self, column = 1, column_name = '', grid_number = 1):
        """
        Clicks on a Cell of a Grid Header.

        :param column: The column index that should be clicked.
        :type column: int
        :param column_name: The column index that should be clicked.
        :type row_number: str
        :param grid_number: Grid number of which grid should be checked when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int

        Usage:

        >>> # Calling the method:
        >>> oHelper.ClickGridHeader(column = 1 , grid_number =  1)
        >>> oHelper.ClickGridHeader(column_name = 'Código' , grid_number =  1)
        >>> oHelper.ClickGridHeader(column = 1 , grid_number =  2)
        """
        self.__webapp.ClickGridHeader(column, column_name, grid_number)

    def ClickIcon(self, icon_text, position=1):
        """
        Clicks on an Icon button based on its tooltip text.

        :param icon_text: The tooltip text.
        :type icon_text: str
        :param position: Position which element is located. - **Default:** 1
        :type position: int

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickIcon("Add")
        >>> oHelper.ClickIcon("Edit")
        """
        self.__webapp.ClickIcon(icon_text, position)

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
        self.__webapp.ClickCheckBox(label_box_name,position, double_click)

    def ClickLabel(self, label_name):
        """
        Clicks on a Label on the screen.

        :param label_name: The label name
        :type label_name: str

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickLabel("Search")
        """
        self.__webapp.ClickLabel(label_name)

    def GetValue(self, field, grid=False, line=1, grid_number=1, grid_memo_field=False, position=0):
        """
        Gets the current value or text of element.

        :param field: The field or label of a field that must be checked. If the column is a colored status,
         you must set the field as "" , ex: GetValue("", grid=True, position= 1)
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
        return self.__webapp.GetValue(field, grid, line, grid_number, grid_memo_field, position)

    def GetIniValue(self, key, section='', ini_path=''):
        """
        Gets a value from an ini file.

        :param section: The section of the ini file.
        :type section: str
        :param key: The key of the ini file.
        :type key: str
        :param ini_path: The path to the appserver ini file. - **Default:** appserver folder defined in config.json
        :type ini_path: str
        :return: The value of the key in the ini file.
        :rtype: str

        Usage:

        >>> # Calling the method:
        >>> value = oHelper.GetIniValue(key="sourcepath", section="PROTHEUS_ENVIRONMENT")
        >>> #--------------------------------------------------
        >>> # Calling the method with custom ini path:
        >>> value = oHelper.GetIniValue(key="dbport", ini_path="C:\\TOTVS\\Protheus12\\appserver")

        """
        return self.__webapp.get_ini_value(key, section, ini_path)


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
        self.__webapp.LoadGrid()

    def LogOff(self):
        """
        Logs out of the Protheus Webapp.
        
        .. note::
            Do not use this method in any routine. Use on home screen.

        Usage:

        >>> # Calling the method.
        >>> oHelper.LogOff()
        """
        self.__webapp.LogOff()

    def Finish(self):
        """
        Exit the Protheus Webapp.

        Usage:

        >>> # Calling the method.
        >>> oHelper.Finish()
        """
        self.__router.Finish()

    def MessageBoxClick(self, button_text):
        """
        Clicks on desired button inside a Messagebox element.

        :param button_text: Desired button to click.
        :type button_text: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.MessageBoxClick("Ok")
        """
        self.__webapp.MessageBoxClick(button_text)

    def Program(self, program_name: str, module: str = ''):
        """
        Method that sets the program in the initial menu search field.

        .. note::
            Only used when the Initial Program is the module Ex: SIGAFAT.

        :param program_name: The program name
        :type program_name: str
        :param module: Module name that will be selected in the "Change module" dialog after choosing the routine. If not provided and the dialog appears, the first available module will be selected. Only applies to New Home (POUI). - **Default:** "" (empty string)
        :type module: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.Program("MATA020")
        >>> oHelper.Program("FINA410", module="Controle de Lojas")
        """
        self.__router.Program(program_name=program_name, module=module)

    def RestoreParameters(self):
        """
        Restores parameters to previous value in CFG screen. Should be used after a **SetParameters** call.

        Usage:

        >>> # Adding Parameter:
        >>> oHelper.AddParameter("MV_MVCSA1", "", ".F.", ".F.", ".F.")
        >>> # Calling the method:
        >>> oHelper.SetParameters()
        """
        self.__webapp.RestoreParameters()

    def ScrollGrid(self, column, match_value, grid_number=1):
        """
        Scrolls Grid until a matching column is found.

        :param field: The column to be matched.
        :type field: str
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
        self.__webapp.ScrollGrid(column, match_value, grid_number)

    def Screenshot(self, filename):
        """
        Takes a screenshot and saves on the screenshot folder defined in config.

        :param filename: The name of the screenshot file.
        :type: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.Screenshot(filename="myscreenshot")
        """
        self.__webapp.take_screenshot(filename)

    def F3(self, field: str, name_attr: bool = False, send_key: bool = False) -> None:
        """
        Opens the field's lookup (query) search window, used to search and select a value for a field.

        :param field: The label or the internal name of the field to search.
        :type field: str
        :param name_attr: Set to True to search the field by its internal name instead of its label. - **Default:** False
        :type name_attr: bool
        :param send_key: Set to True to open the search window by sending the F3 key instead of clicking the lookup icon. - **Default:** False
        :type send_key: bool

        Usage:

        >>> # To search using a label name:
        >>> oHelper.F3("Cód")
        >>> #------------------------------------------------------------------------
        >>> # To search using the internal name of a field:
        >>> oHelper.F3(field='A1_EST', name_attr=True)
        >>> #------------------------------------------------------------------------
        >>> # To search using the internal name and opening with the F3 key instead of a click:
        >>> oHelper.F3(field='A1_EST', name_attr=True, send_key=True)
        """
        self.__webapp.standard_search_field(field, name_attr, send_key)
    
    def SetupTSS(self, initial_program="", environment=""):
        """
        Prepare the Protheus Webapp TSS for the test case, filling the needed information to access the environment.

        .. note::
            This method use the user and password from config.json.

        :param initial_program: The initial program to load.
        :type initial_program: str
        :param environment: The initial environment to load.
        :type environment: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetupTSS("TSSMANAGER", "SPED")
        """
        self.__webapp.SetupTSS(initial_program, environment)

    def SearchBrowse(self, term=None, key=None, identifier=None, index=False, column=None, filters=[]):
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
         - **Default:** []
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
        >>> oHelper.SearchBrowse("D MG 001", identifier="Products")
        >>> #------------------------------------------------------------------------
        >>> # To search using an index instead of name for the search key:
        >>> oHelper.SearchBrowse("D MG 001", key=2, index=True)
        >>> #------------------------------------------------------------------------
        >>> # To search using the first search box and a chosen column:
        >>> oHelper.SearchBrowse("D MG 001", column="Nome")
        >>> #------------------------------------------------------------------------
        >>> #------------------------------------------------------------------------
        >>> # To search using the first search box and a chosen columns:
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
        self.__router.SearchBrowse(term, key, identifier, index, column, filters)


    def SetBranch(self, branch):
        """
        Chooses the branch on the branch selection screen.

        :param branch: The branch that would be chosen.
        :type branch: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetBranch("D MG 01 ")
        """
        self.__webapp.SetBranch(branch)

    def SetButton(self, button, sub_item="", position=1, check_error=True, is_browse=False):
        """
        Method that clicks on a button on the screen.

        :param button: Button to be clicked.
        :type button: str
        :param sub_item: Sub item to be clicked inside the first button, if the sub_item is also a menu with sub items, separate sub items of the sub item with comma and spaces. - **Default:** "" (empty string)
        :type sub_item: str
        :param position: Position which element is located. - **Default:** 1
        :type position: int
		
        .. note::
            If the `sub_item` is also a menu with other elements, it is necessary to add a comma and a space for each menu and item.
			`self.oHelper.SetButton("Other Actions", sub_item="Delete, Residue")`

        > ⚠️ **Warning:**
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
		>>> # Calling the method to click on a sub item in a sub item that is inside a button.
        >>> oHelper.SetButton("Other Actions", "Delete, Delete")
        """
        self.__router.SetButton(button, sub_item, position, check_error=check_error, is_browse=is_browse)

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
        self.__webapp.SetFilePath(value, button)

    def SetFocus(self, field, grid_cell=False, row_number=1, position=1):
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
        """
        self.__webapp.SetFocus(field, grid_cell, row_number, position)

    def SetKey(self, key, grid=False, grid_number=1,additional_key="", wait_show = "", step = 3, wait_change=True):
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
        >>> # Calling the method when you expected new window or text appears on the screen:
        >>> oHelper.SetKey( key = "F12", wait_show="Parametros", step = 3 )
        >>> #--------------------------------------
        >>> # Calling the method with special keys (using parameter additional_key):
        >>> oHelper.SetKey(key="CTRL", additional_key="A")
        """
        self.__webapp.SetKey(key, grid, grid_number,additional_key, wait_show, step, wait_change)

    def SetLateralMenu(self, menuitens, save_input=True, click_menu_functional=False, 
                       program_name:str = '', module: str = ''):
        """
        Navigates through the lateral menu using provided menu path.
        e.g. "MenuItem1 > MenuItem2 > MenuItem3"

        :param menuitens: String with the path to the menu.
        :type menuitens: str
        :param save_input: Keeps compatibility with WebApp lateral menu behavior. - **Default:** True
        :type save_input: bool
        :param click_menu_functional: Uses functional menu click strategy in WebApp. - **Default:** False
        :type click_menu_functional: bool
        :param program_name: Program name to be used in New Home (POUI) when routine descriptions are duplicated. - **Default:** "" (empty string)
        :type program_name: str
        :param module: Module abbreviation used to differentiate routines with the same name in New Home (POUI). - **Default:** "" (empty string)
        :type module: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetLateralMenu("Updates > Registers > Products > Groups")
        >>> oHelper.SetLateralMenu("Updates > Registers > Products > Groups", program_name="CRDA200", module="CRD")
        """
        self.__router.SetLateralMenu(menuitens, save_input, click_menu_functional, 
                                     program_name=program_name, module=module)

    def SetParameters(self):
        """
        Sets the parameters in CFG screen. The parameters must be passed with calls for **AddParameter** method.

        Usage:

        >>> # Adding Parameter:
        >>> oHelper.AddParameter("MV_MVCSA1", "", ".F.", ".F.", ".F.")
        >>> # Calling the method:
        >>> oHelper.SetParameters()
        """
        self.__webapp.SetParameters()

    def SetTabEDAPP(self, table_name):
        """
        Chooses the table on the generic query (EDAPP).

        :param table: The table that would be chosen.
        :type table: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetTabEDAPP("AAB")
        """
        self.__webapp.SetTabEDAPP(table_name)

    def SetValue(self, field, value, grid=False, grid_number=1, ignore_case=True, row=None, name_attr=False, position = 1, check_value=None, grid_memo_field=False, range_multiplier=None, direction=None, duplicate_fields=[]):
        """
        Sets value of an input element.

        .. note::
            Attention don't use  position parameter with  grid parameter True.

        :param field: The field name or label to receive the value
        :type field: str
        :param value: The value to be inputted on the element.
        :type value: str
        :param grid: Boolean if this is a grid field or not. - **Default:** False
        :type grid: bool
        :param grid_number: Grid number of which grid should be inputted when there are multiple grids on the same screen. - **Default:** 1
        :type grid_number: int
        :param ignore_case: Boolean if case should be ignored or not. - **Default:** True
        :type ignore_case: bool
        :param row: Row number that will be filled
        :type row: int
        :param name_attr: Boolean if search by Name attribute must be forced. - **Default:** False
        :type name_attr: bool
        :param check_value: Boolean ignore input check - **Default:** True
        :type name_attr: bool
        :param position: Position which element is located. - **Default:** 1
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
        >>> # Calling method to input value on a field using by label name:
        >>> oHelper.SetValue("Codigo", "000001")
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field using by an existing label name:
        >>> oHelper.SetValue(field = "Codigo", value = "000002", position = 2)
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field that is a grid:
        >>> oHelper.SetValue("Client", "000001", grid=True)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to checkbox value on a field that is a grid:
        >>> oHelper.SetValue('Confirmado?', True, grid=True)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field that is on the second grid of the screen:
        >>> oHelper.SetValue("Order", "000001", grid=True, grid_number=2)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to input value on a field that is a grid (2) *Will not attempt to verify the entered value. Run only once.* :
        >>> oHelper.SetValue("Order", "000001", grid=True, grid_number=2, check_value = False)
        >>> oHelper.LoadGrid()
        >>> #--------------------------------------
        >>> # Calling method to input value in cases that have duplicate fields:
        >>> oHelper.SetValue('Tipo Entrada' , '073', grid=True, grid_number=2, name_attr=True)
        >>> self.oHelper.SetValue('Tipo Entrada' , '073', grid=True, grid_number=2, name_attr=True, duplicate_fields=['tipo entrada', 10])
        >>> oHelper.LoadGrid()
        """
        self.__webapp.SetValue(field, value, grid, grid_number, ignore_case, row, name_attr, position, check_value, grid_memo_field, range_multiplier, direction, duplicate_fields)

    def Setup(self, initial_program,  date="", group="99", branch="01", module=""):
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

        Usage:

        >>> # Calling the method:
        >>> oHelper.Setup("SIGAFAT", "18/08/2018", "T1", "D MG 01 ")
        """
        self.__webapp.Setup(initial_program, date, group, branch, module)

    def SetTIRConfig(self, config_name, value):
        """
        Changes a value of a TIR internal config during runtime.

        This could be useful for TestCases that must use a different set of configs
        than the ones defined at **config.json**

        Available configs:

        - Url
        - Environment
        - User
        - Password
        - Language
        - DebugLog
        - TimeOut
        - InitialProgram
        - Routine
        - Date
        - Group
        - Branch
        - Module

        :param config_name: The config to be changed.
        :type config_name: str
        :param value: The value that would be set.
        :type value: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.SetTIRConfig(config_name="date", value="30/10/2018")
        """
        self.__webapp.SetTIRConfig(config_name, value)

    def Start(self):
        """
        Opens the browser maximized and goes to defined URL.

        Usage:

        >>> # Calling the method:
        >>> oHelper.Start()
        """
        self.__webapp.Start()

    def TearDown(self):
        """
        Closes the webdriver and ends the test case.

        Usage:

        >>> #Calling the method
        >>> inst.oHelper.TearDown()
        """
        self.__webapp.TearDown()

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
        self.__webapp.WaitFieldValue(field, expected_value)

    def WaitHide(self, string, timeout=None, throw_error=True, match_case=False):
        """
        Search string that was sent and wait hide the elements.

        :param itens: String that will hold the wait.
        :type string: str
        :param timeout: Timeout that wait before return.
        :type timeout: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.WaitHide("Processing")
        """
        self.__webapp.WaitHide(string, timeout, throw_error, match_case)


    def WaitProcessing(self, string, match_case=False, timeout=None, stable_time=3):
        """
        Uses WaitShow and WaitHide to Wait a Processing screen

        :param string: String that will hold the wait.
        :type string: str
        :param match_case: Whether to match case - **Default:** False
        :type match_case: bool
        :param timeout: Maximum time to wait in seconds - **Default:** 1200
        :type timeout: int
        :param stable_time: Time in seconds the element must remain absent - **Default:** 5
        :type stable_time: int

        Usage:

        >>> # Calling the method:
        >>> oHelper.WaitProcessing("Processing")
        >>> # Calling the method with custom stable time:
        >>> oHelper.WaitProcessing("Processing", stable_time=10)
        """
        self.__webapp.WaitProcessing(string, timeout, match_case, stable_time=stable_time)

    def WaitShow(self, string, timeout=None, throw_error=True, match_case=False):
        """
        Search string that was sent and wait show the elements.

        :param itens: String that will hold the wait.
        :type string: str
        :param timeout: Timeout that wait before return.
        :type timeout: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.WaitShow("Processing")
        """
        self.__webapp.WaitShow(string, timeout, throw_error, match_case)

    def IfExists(self, string='', timeout=5):
        """
        Returns True if element exists in timeout or return False if not exist.

        :param string: String that will hold the wait.
        :type string: str
        :param timeout: Timeout that wait before return.
        :type timeout: str

        Usage:

        >>> # Calling the method:
        >>> exist = oHelper.IfExists("Aviso", timeout=10)
        >>> if oHelper.IfExists("Aviso", timeout=10):
        >>>     print('Found!')
        """

        return self.__webapp.WaitShow(string, timeout, throw_error=False)

    def ClickTree(self, treepath, right_click=False, position=1, tree_number=1):
        """
        Clicks on TreeView component.

        :param treepath: String that contains the access path for the item separate by ">" . 
        :type string: str
        :param right_click: Clicks with the right button of the mouse in the last element of the tree.
        :type string: bool
        :param tree_number: Tree position for cases where there is more than one tree on exibits.
        :type string: int

        Usage:

        >>> # Calling the method:
        >>> oHelper.ClickTree("element 1 > element 2 > element 3")
        >>> # Right Click example:
        >>> oHelper.ClickTree("element 1 > element 2 > element 3", right_click=True)
        >>> # tree_number example:
        >>> oHelper.ClickTree("element 1 > element 2 > element 3", position=2)
        """ 
        self.__webapp.ClickTree(treepath=treepath, right_click=right_click, position=position, tree_number=tree_number)

    def GridTree(self, column, treepath,  right_click=False):
        """
        Clicks on Grid TreeView component.

        :param treepath: String that contains the access path for the item separate by ">" .
        :type string: str
        :param right_click: Clicks with the right button of the mouse in the last element of the tree.
        :type string: bool

        Usage:

        >>> # Calling the method:
        >>> oHelper.GridTree("element 1 > element 2 > element 3")
        >>> # Right GridTree example:
        >>> oHelper.GridTree("element 1 > element 2 > element 3", right_click=True)
        
        """ 
        self.__webapp.GridTree(column, treepath, right_click)
        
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

        return self.__webapp.GetText(string_left, string_right)
    
    def CheckHelp(self, text="", button="", text_help="", text_problem="", text_solution="", verbosity=False):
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

        return self.__webapp.CheckHelp(text, button, text_help, text_problem, text_solution, verbosity)

    def ClickMenuPopUpItem(self, text, right_click=False, position = 1):
        """
        Clicks on MenuPopUp Item based in a text

        :param text: Text in MenuPopUp to be clicked.
        :type text: str
        :param right_click: Button to be clicked.
        :type button: bool
        :param position: index item text
        :type position: int

        Usage:

        >>> # Calling the method.
        >>> oHelper.ClickMenuPopUpItem("Label")
        >>> # Calling the method using position.
        >>> oHelper.ClickMenuPopUpItem("Label", position = 2)
        """
        return self.__webapp.ClickMenuPopUpItem(text, right_click, position = position)


    def GetRelease(self):
        """
        Get the current release from Protheus.

        :return: The current release from Protheus.
        :type: str
        
        Usage:

        >>> # Calling the method:
        >>> oHelper.GetRelease()
        >>> # Conditional with method:
        >>> # Situation: Have a input that only appears in release greater than or equal to 12.1.027
        >>> if self.oHelper.GetRelease() >= '12.1.027':
        >>>     self.oHelper.SetValue('AK1_CODIGO', 'codigo_CT001')
        """

        return self.__webapp.get_release()
    
    def ClickListBox(self, text):
        """
        Clicks on Item based in a text in a window tlistbox

        :param text: Text in windows to be clicked.
        :type text: str

        Usage:

        >>> # Calling the method.
        >>> oHelper.ClickListBox("text")
        """
        
        return self.__webapp.ClickListBox(text)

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
        self.__webapp.ClickImage(img_name,double_click)
    
    def ClickMenuFunctional(self,menu_name,menu_option):
        """Click on the functional menu.
        :param menu_option: Item to be clicked.
        :type menu_option: src

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickMenuFunctional("label","button") 
        """
        self.__webapp.ClickMenuFunctional(menu_name,menu_option)

    def ProgramScreen(self, initial_program=""):
        """
        Fills the first screen of Protheus with the first program to run.
        :param initial_program: The initial program to load
        :type initial_program: str

        Usage:

        >>> # Calling the method:
        >>> self.oHelper.ProgramScreen("SIGAADV")
        """
        self.__webapp.program_screen(initial_program)
    
    def OpenCSV(self, csv_file='', delimiter=';', column=None, header=None, filter_column=None, filter_value=''):
        """
        Returns a dictionary when the file has a header in another way returns a list
        The folder must be entered in the CSVPath parameter in the config.json.

        .. note::
            This method return data as a string if necessary use some method to convert data like int().

        >>> config.json
        >>> '"CSVPath": "C:\\temp"'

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
        :param filter_data: If you want filter a value by column, this parameter need to be a True value
        :type filter_data: bool

        >>> # Call the method:
        >>> file_csv = self.oHelper.OpenCSV(delimiter=";", csv_file="no_header.csv")

        >>> file_csv_no_header_column = self.oHelper.OpenCSV(column=0, delimiter=";", csv_file="no_header_column.csv")

        >>> file_csv_column = self.oHelper.OpenCSV(column='CAMPO', delimiter=";", csv_file="header_column.csv", header=True)

        >>> file_csv_pipe = self.oHelper.OpenCSV(delimiter="|", csv_file="pipe_no_header.csv")

        >>> file_csv_header = self.oHelper.OpenCSV(delimiter=";", csv_file="header.csv", header=True)

        >>> file_csv_header_column = self.oHelper.OpenCSV(delimiter=";", csv_file="header.csv", header=True)

        >>> file_csv_header_pipe = self.oHelper.OpenCSV(delimiter="|", csv_file="pipe_header.csv", header=True)

        >>> file_csv_header_filter = self.oHelper.OpenCSV(delimiter=";", csv_file="header.csv", header=True, filter_column='CAMPO', filter_value='A00_FILIAL')

        >>> file_csv _no_header_filter = self.oHelper.OpenCSV(delimiter=";", csv_file="no_header.csv", filter_column=0, filter_value='A00_FILIAL')
        """
        return self.__webapp.open_csv(csv_file, delimiter, column, header, filter_column, filter_value)

    def StartDB(self):
        """

        :return: connection object

        Usage:

        >>> # Call the method:
        >>> self.oHelper.StartDB()
        """
        return self.__database.connect_database()

    def StopDB(self, connection):
        """

        :param connection: connection object
        :type connection: object

        Usage:

        >>> # Call the method:
        >>> self.oHelper.StopDB(connection)
        """
        self.__database.connect_database()

    def QueryExecute(self, query, database_driver="", dbq_oracle_server="", database_server="", database_port=1433, database_name="", database_user="", database_password=""):
        """
        Return a dictionary if the query statement is a SELECT otherwise print a number of row 
        affected in case of INSERT|UPDATE|DELETE statement.

        .. note::  
            Default Database information is in config.json another way is possible put this in the QueryExecute method parameters:
            Parameters:
            "DBDriver": "",
            "DBServer": "",
            "DBName": "",
            "DBUser": "",
            "DBPassword": ""

        .. note::        
            Must be used an ANSI default SQL statement.

        .. note::        
            dbq_oracle_server parameter is necessary only for Oracle connection.
        
        :param query: ANSI SQL estatement query
        :type query: str
        :param database_driver: ODBC Driver database name or Oracle Driver name.
        :type database_driver: str
        :param dbq_oracle_server: Only for Oracle: DBQ format:Host:Port/oracle instance
        :type dbq_oracle_server: str
        :param database_server: Database Server Name
        :type database_server: str
        :param database_port: Database port default port=1521
        :type database_port: int
        :param database_name: Database Name
        :type database_name: str
        :param database_user: User Database Name
        :type database_user: str
        :param database_password: Database password
        :type database_password: str

        Usage:

        >>> # Call the method:
        >>> self.oHelper.QueryExecute("SELECT * FROM SA1T10")
        >>> self.oHelper.QueryExecute("SELECT * FROM SA1T10", database_driver="DRIVER_ODBC_NAME", database_server="SERVER_NAME", database_name="DATABASE_NAME", database_user="sa", database_password="123456")
        >>> # Oracle ODBC Example:
        >>> self.oHelper.QueryExecute("SELECT * FROM SA1T10", database_driver="Oracle in OraClient19Home1", dbq_oracle_server="Host:Port/oracle instance", database_server="SERVER_NAME", database_name="DATABASE_NAME", database_user="sa", database_password="123456")
        >>> # Oracledb Example:
        >>> self.oHelper.QueryExecute("SELECT * FROM SA1T10", database_driver="Oracle", database_server="localhost/freepdb1", database_user="system", database_password="Oracle123")
        """
        return self.__webapp.query_execute(query, database_driver, dbq_oracle_server, database_server, database_port, database_name, database_user, database_password)

    def GetConfigValue(self, json_key):
        """

        :param json_key: Json Key in config.json
        :type json_key: str
        :return: Json Key item in config.json
        """
        return self.__webapp.get_config_value(json_key)

    def ReportComparison(self, base_file="", current_file=""):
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
        :type base_file: str
        :param current_file: Current file recently impressed, this file is use to generate file_auto automatically.
        :type current_file: str

        Usage:

        >>> # File example:
        >>> # acda080rbase.##r
        >>> # acda080rauto.##r
        >>> # Calling the method:
        >>> self.oHelper.ReportComparison(base_file="acda080rbase.##r", current_file="acda080rauto.##r")
        """

        return self.__webapp.report_comparison(base_file, current_file)

    def GetGrid(self, grid_number=1, grid_element = None):
        """
        Gets a grid BeautifulSoup object from the screen.

        :param grid_number: The number of the grid on the screen.
        :type: int
        :param grid_element: Grid class name in HTML ex: ".tgrid" Default:If None return all webapp classes.
        :type: str
        :return: Grid BeautifulSoup object
        :rtype: BeautifulSoup object

        Class css selector sintaxe:
        .class	.intro	Selects all elements with class="intro"

        Usage:

        >>> # Calling the method:
        >>> my_grid = self.get_grid()
        >>> my_grid = self.get_grid(grid_element='.dict-msbrgetdbase')
        """

        return self.__webapp.get_grid_content(grid_number, grid_element)

    def LengthGridLines(self, grid):
        """
        Returns the length of the grid.
        :return:
        """

        return self.__webapp.LengthGridLines(grid)

    def InputByLocator(self, selector='', locator='', value=''):
        """

        .. note::
            Necessary import "By" class in the script: from tir.technologies.core.base import By

        .. note::
            For more information check this out: https://selenium-python.readthedocs.io/locating-elements.html

        .. warning::
            Use only in cases where it is not possible to use a label or name attribute.
            Any interface change can directly impact the script. Evaluate the possibility of changing the interface
            before using these methods in the script.

        :param selector: The type of selector to use (e.g., 'css', 'xpath', 'id').
        :type selector: str
        :param locator: The locator expression to identify the element. (e.g., By.CSS_SELECTOR, By.ID)
        :type locator: str
        :param value: The value to be used (e.g., for input or interaction).
        :type value: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.InputByLocator(selector='COMP7526', locator=By.ID, value='teste')
        :return: None
        """
        return self.__webapp.filling_input_by_locator(selector, locator, value, shadow_root=True)

    def ClickByLocator(self, selector='', locator='', right_click=False):
        """

        .. note::
            Necessary import "By" class in the script: from tir.technologies.core.base import By

        .. note::
            For more information check this out: https://selenium-python.readthedocs.io/locating-elements.html

        .. warning::
            Use only in cases where it is not possible to use a label or name attribute.
            Any interface change can directly impact the script. Evaluate the possibility of changing the interface
            before using these methods in the script.

        :param selector: The type of selector to use (e.g., 'css', 'xpath', 'id').
        :type selector: str
        :param locator: The locator expression to identify the element. (e.g., By.CSS_SELECTOR, By.ID)
        :type locator: str
        :param right_click: Perform a right-click action if True (default is False).
        :type right_click: bool

        Usage:

        >>> # Calling the method:
        >>> oHelper.ClickByLocator(selector='COMP7536', locator=By.ID)
        :return: None
        """
        return self.__webapp.click_by_locator(selector, locator, right_click, shadow_root=True)
    
    def AddProcedure(self, procedure, group):
        """
        Install/Desinstall a procedure in CFG to be set by SetProcedures method.

        :param procedure: The procedure to be clicked in edit screen.
        :type branch: str
        :param group: The group name.
        :type parameter: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.AddProcedure("01", "T1")
        """
        return self.__webapp.AddProcedure(procedure, group)
    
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
        return self.__webapp.SetProcedures(is_procedure_install)


    def GetLineNumber(self, values, columns=[], grid_number=0):
        """

        :param values: values composition expected in respective columns
        :param columns: reference columns used to get line
        :param grid_number:
        :return:
        """
        return self.__webapp.GetLineNumber(values,columns,  grid_number)


    def SetCalendar(self, day='', month='', year=''):
        """
        Set date on Calendar without input field

        :param day: day disered
        :type day: str
        :param month: month disered
        :type month: str
        :param year: year disered
        :type year: str
        """
        return self.__webapp.SetCalendar(day, month, year)

    def ReplaceSlash(self, path):
        """

        :param path: Path that will be normalized depending on operating system(Windows, Linux).
        :type path: str
        :return: Returns the path with the correct slash according to the OS
        """
        return self.__webapp.replace_slash(path)


    def CurrentWorkDirectory(self):

        """

        :return: Returns the current working directory
        """

        return os.chmod()


    def StartSchedule(self):
        """Access de Schedule settings and Start all itens

        """
        return self.__webapp.set_schedule(schedule_status=True)


    def StopSchedule(self):
        """Access de Schedule settings and Stop all itens

        """
        return self.__webapp.set_schedule(schedule_status=False)


    def SetRouteMock(self, route, sub_route="", registry=False):
        """Adds a new mock route entry to the appserver.ini configuration file.

        This method is used to configure mock routes for development or testing environments.
        The route is added to the ``appserver.ini`` file, optionally including a sub-route.
        If ``registry`` is set to True, the sub route '/registry also will be added as the endpoint.

        :param route: The main route to be added to the configuration file.
        :type route: str
        :param sub_route: An optional sub-route appended to the main route. Defaults to an empty string.
        :type sub_route: str
        :param registry: Whether the registry endpoint should also be registered as sub route  . Defaults to False.
        :type registry: bool
        :returns: None
        :rtype: None
        """
        self.__webapp.set_mock_route(route, sub_route=sub_route, registry=registry)


    def GetRouteMock(self):
        """Get server mock route set in config.json file

        """
        return self.__webapp.get_route_mock()


    def RestRegistry(self):
        """Restore registry keys in appserver.ini to start point

        """
        return self.__webapp.rest_resgistry()


    def IsNewBrowse(self):
        """
        This method checks if the current browse is the new version with poui or the old one,
        returning a boolean value.

        >>> # Example using Browse
        >>> if not self.oHelper.IsNewBrowse():
        >>>     self.oHelper.SearchBrowse("D MG 01")
        >>> else:
        >>>     self.oHelperPoui.FilterBrowse(filters=[{"Filial": "D MG 01"}])
        >>> 
        >>> # Example using Button
        >>> if not self.oHelper.IsNewBrowse():
        >>>     self.oHelper.SetButton("Incluir")
        >>> else:
        >>>     self.oHelperPoui.ClickButton("Adicionar")
        """
        return self.__webapp._is_new_browse()

class Apw():

    def __init__(self, config_path=""):

        self.__Apw = ApwInternal()

    def CheckBrowse(self, valores):

        self.__Apw.CheckBrowse(valores)


    def CheckLink(self, Link):

        self.__Apw.CheckLink(Link)


    def ClickLink(self, Link):

        self.__Apw.ClickLink(Link)

    def ClickMenu(self, caminho):

        self.__Apw.ClickMenu(caminho)


    def CloseAlert(self):

        self.__Apw.CloseAlert()

    def CloseWindow(self):

        self.__Apw.CloseWindow()

    def EndCase(self):

        self.__Apw.EndCase()

    def SetButton(self, button, type=''):

        self.__Apw.SetButton(button, type)

    def SetGrid(self, btnFunc="Incluir"):

        self.__Apw.SetGrid(btnFunc)

    def SelectBrowse(self, valores, opcao='', duplo=True):

        self.__Apw.SelectBrowse(valores, opcao, duplo)

    def Setup(self, lblUser="Usuário", lblPassword="Senha", btnAccess="Acessar Portal"):

        self.__Apw.Setup(lblUser, lblPassword, btnAccess)

    def SwitchModal(self, opcao, frame=''):

        self.__Apw.SwitchModal(opcao, frame)

    def SwitchWindow(self, exit=False):

        self.__Apw.SwitchWindow(exit)

    def SearchValue(self, busca, valor, grid=False, btnOk='ok', btnFind='buscar', searchparam='Pesquisar'):

        self.__Apw.SearchValue(busca, valor, grid, btnOk, btnFind, searchparam)

    def SetValue(self, campo, valor, grid=False, linha=0, chknewline=False, disabled=False):

        self.__Apw.SetValue(campo, valor, grid, linha, chknewline, disabled)

    def WaitModal(self, text, opcao="title"):
        self.__Apw.WaitModal(text, opcao)

class Poui():

    def __init__(self, config_path="", autostart=True):
        self.__poui = PouiInternal(config_path, autostart)
        self.config = ConfigLoader()
        self.coverage = self.config.coverage

    def __getattribute__(self, name):
        attr = object.__getattribute__(self, name)

        if callable(attr) and not name.startswith('_'):
            preserve_methods = {'SearchBrowse', 'FilterBrowse', 'SetButton'}
            if name not in preserve_methods:
                try:
                    object.__getattribute__(self, 'config')._flag_is_new_browse = None
                except AttributeError:
                    pass

        return attr

    def ClickMenu(self, menu_item):
        """
        Clicks on the menu-item of the POUI component.
        https://po-ui.io/documentation/po-menu

        :param menu_item:Menu item name
        :type menu_item: str

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickMenu("Contracts")
        """
        self.__poui.ClickMenu(menu_item)
        
    def InputValue(self, field='', value='', position=1):
        """
        Fill the POUI input component.
        https://po-ui.io/documentation/po-input

        :param field: Input text title that you want to fill
        :type field: str
        :param value: Value that fill in input. If a **bool** is passed, the method
            delegates to :meth:`ClickRadio` using the boolean as the desired state.
        :type value: str or bool
        :param position: Position which element is located. - **Default:** 1
        :type position: int

        When the field found by the label is a **po-select**, the method delegates to
        :meth:`ClickSelect`, choosing the option by its text.

        Usage:

        >>> # Call the method:
        >>> oHelper.InputValue('Name', 'Test')
        >>> # Select a radio button (delegates to click_radio):
        >>> oHelper.InputValue('Status', True)
        >>> # Deselect a radio button:
        >>> oHelper.InputValue('Status', False)
        :return: None
        """
        self.__poui.input_value(field, value, position)

    def ClickCombo(self, field='', value='', position=1, second_value='', match_case=True):
        """
        Clicks on the Combo of POUI component.
        https://po-ui.io/documentation/po-combo

        :param field: Combo text title that you want to click.
        :param value: Value that you want to select in Combo.
        :param position: Position which element is located. - **Default:** 1
        :param second_value: Secondary value displayed below the main value. - **Default:** "" (empty string)
        :type second_value: str
        :param match_case: If True, requires exact normalized match; if False, allows partial normalized match. - **Default:** True
        :type match_case: bool

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickCombo('Visão', 'Compras')
        :return:
        """
        self.__poui.click_combo(field, value, position, second_value, match_case)

    def ClickSelect(self, field='', value='', position=1):
        """
        Clicks on the Select of POUI component.
        https://po-ui.io/documentation/po-select

        The option is chosen by the text of the value: first an option with the equal text (case and spaces at
        the edges are ignored), then, if there is none, the first option that starts with the value. Only enabled
        options are considered. If several options match at the same level, the first one is used and a warning is
        logged. If no option matches, an error (log_error) is raised. A piece from the middle of the option text
        does not match.

        :param field: Select text title that you want to click.
        :type field: str
        :param value: Value that you want to select in Select.
        :type value: str
        :param position: Position which element is located. - **Default:** 1
        :type position: int

        :return: None
        :rtype: None

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickSelect('Espécie', 'Compra')
        >>> # The option 'D MG 01 -Filial BELO HOR' is selected by the start of its text:
        >>> oHelper.ClickSelect('Filial', 'D MG 01')
        """
        self.__poui.click_select(field, value, position)

    def ClickMultiSelect(self, field='', value='', position=1, select_all=False):
        """
        Selects options of a POUI Multiselect component, keeping only the requested options marked.
        https://po-ui.io/documentation/po-multiselect

        Options are matched by visible text: equal text first, then text that starts with the value
        (case and edge spaces are ignored). Previous selections of the field are removed before the
        first value. Texts passed to this method (field label, values and the "Select all" text) must
        be in the screen language: the method does not translate them.

        :param field: Visible label of the multiselect.
        :type field: str
        :param value: Option text, or list of option texts, to keep selected. A text equal to the
                      "Select all" item selects every option. Inside a list that text is a regular value. - **Default:** ''
        :type value: str or list[str]
        :param position: Position of the multiselect when more than one has the same label. - **Default:** 1
        :type position: int
        :param select_all: Selects every option. Cannot be used together with value. - **Default:** False
        :type select_all: bool
        :return: None
        :rtype: None

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickMultiSelect('Filial', 'D MG 01')
        >>> oHelper.ClickMultiSelect('Filial', ['D MG 01', 'D MG 02'])
        >>> oHelper.ClickMultiSelect('Filial', select_all=True)
        """
        self.__poui.click_multiselect(field, value, position, select_all)

    def ClickButton(self, button='', position=1):
        """
        Clicks on the Button of POUI component.
        https://po-ui.io/documentation/po-button

        :param field: Button to be clicked.
        :param position: Position which element is located. - **Default:** 1

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickButton('Cancelar')
        :return:
        """
        self.__poui.click_button(button, position, selector="po-button, po-dropdown", container=False)

    def AssertFalse(self, expected=False, script_message=''):
        """
        Defines that the test case expects a False response to pass

        Usage:

        >>> #Instantiating the class
        >>> inst.oHelper = Webapp()
        >>> #Calling the method
        >>> inst.oHelper.AssertFalse()
        """
        self.__poui.AssertFalse(expected, script_message)

    def AssertTrue(self, expected=True, script_message=''):
        """
        Defines that the test case expects a True response to pass

        Usage:

        >>> #Calling the method
        >>> inst.oHelper.AssertTrue()
        """
        self.__poui.AssertTrue(expected, script_message)

    def ClickWidget(self, title='', action='', position=1, radio_input=False):
        """
        Clicks on the Widget or Widget action of POUI component.
        https://po-ui.io/documentation/po-widget

        :param tittle: Widget text title that you want to click.
        :param action: The name of action to be clicked
        :param position: Position which element is located. - **Default:** 1
        :param radio_input: If True, after finding the Widget (or its action) element, searches for the radio input
         (po-radio or input[type='radio']) inside it and clicks on it instead of the element itself.
         If there is more than one radio, the first one is used. - **Default:** False
        :type radio_input: bool

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickWidget(title='LEad Time SC x PC', action='Detalhes', position=1)
        >>> # Clicking on the radio input inside the Widget:
        >>> oHelper.ClickWidget(title='LEad Time SC x PC', radio_input=True)
        :return:
        """
        self.__poui.ClickWidget(title, action, position, radio_input)

    def TearDown(self):
        """
        Closes the webdriver and ends the test case.

        Usage:

        >>> #Calling the method
        >>> inst.oHelper.TearDown()
        """
        self.__poui.TearDown()
        
    def POSearch(self, content='', placeholder=''):
        """
        Fill the POUI Search component.
        https://po-ui.io/documentation/po-page-dynamic-search

        :param content: Content to be Search.
        :type content: str
        :param placeholder: Placeholder of the search input, used to select it when there is more than one.
        :type placeholder: str
        :return: None

        Usage:

        >>> # Call the method:
        >>> oHelper.POSearch(content='Content to be Search')
        """
        self.__poui.POSearch(content, placeholder)

    def ClickTable(self, first_column=None, second_column=None, first_content=None, second_content=None, table_number=1,
                   itens=False, click_cell=None, checkbox=None, radio_input=None, columns=None, values=None, match_all=False, icon_class=None):
        """
            Clicks on the Table of POUI component.
            https://po-ui.io/documentation/po-table
            and
            https://thf.dev.totvs.app/v19/documentation/thf-grid

            Supports both legacy and new syntax:

            **Legacy syntax (Deprecated):**
            Use `first_column`, `second_column`, `first_content`, `second_content` parameters.
            Will be removed in future versions.
            >>> oHelper.ClickTable("Code", "", "000001", "", click_cell="Edit")
            >>> oHelper.ClickTable("Code", "Name", "000001", "John", click_cell="Edit")

            **New syntax (recommended):**
            Use `columns` and `values` parameters for cleaner, more flexible filtering.
            >>> oHelper.ClickTable(columns='Code', values='000001', click_cell='Edit')
            >>> oHelper.ClickTable(columns=['Code', 'Name'], values=['000001', 'John'], click_cell='Edit')

            :param first_column: [DEPRECATED] First column name to filter
            :type first_column: str
            :param second_column: [DEPRECATED] Second column name to filter
            :type second_column: str
            :param first_content: [DEPRECATED] Value to match in first column
            :type first_content: str
            :param second_content: [DEPRECATED] Value to match in second column
            :type second_content: str
            :param table_number:  Table position number when multiple table exist - **Default:** 1
            :type table_number: int
            :param itens: [DEPRECATED] Click all items matching criteria - **Default:** False
            :type itens: bool
            :param click_cell: Column name where the click action should occur.
                If you need to select rows consider to use checkbox or radio_input parameters - **Default:** None
            :type click_cell: str
            :param checkbox: If True/False, toggles checkbox to that state - **Default:** None
            :type checkbox: bool
            :param radio_input: Desired radio button state (True/False). The method clicks until this state is reached - **Default:** None
            :type radio_input: bool
            :param columns: Column name(s) to filter. Can be a string, or list
            :type columns: str or list
            :param values: Value(s) to match in columns. Can be a string, or list
            :type values: str or list
            :param match_all: If True, performs action on all matching rows. If False, only first match - **Default:** False
            :type match_all: bool
            :param icon_class: Icon class name to click within the row. Supports partial class name
                matching (e.g., 'arrow-up-right', 'ph-arrow-up-right', 'an-arrow-up-right') - **Default:** None
            :type icon_class: str

            Usage:

            >>> # Legacy calls (deprecated):
            >>> oHelper.ClickTable("Branch", "", "D MG 01", "", click_cell="Edit")
            >>> oHelper.ClickTable("Code", "Name", "000001", "John")
            >>> oHelper.ClickTable("Code", "", "000001", "", itens=True)

            >>> # New calls (recommended):
            >>> oHelper.ClickTable(columns='Branch', values='D MG 01', click_cell='Edit')
            >>> # New syntax - Multiple columns filter:
            >>> oHelper.ClickTable(columns=['Code', 'Name'], values=['000001', 'John'], click_cell='Actions')
            >>> # New syntax - Toggle checkbox:
            >>> oHelper.ClickTable(columns='Code', values='000001', checkbox=True)
            >>> # New syntax - Toggle radio button:
            >>> self.oHelper_Poui.ClickTable(columns='Filial', values='D MG 01', radio_input=True)
            >>> # New syntax - Untoggle radio button:
            >>> self.oHelper_Poui.ClickTable(columns='Filial', values='D MG 01', radio_input=False)
            >>> # New syntax - Click all matching rows:
            >>> oHelper.ClickTable(columns='Status', values='Active', match_all=True)
            >>> # New syntax - Click icon in row:
            >>> oHelper.ClickTable(columns='Code', values='000001', icon_class='an an-arrow-up-right')
            >>> # Click icon in specific column:
            >>> oHelper.ClickTable(columns='Code', values='000001', click_cell='Actions', icon_class='an an-arrow-up-right')

            .. warning::
                Do not mix legacy and new syntax in the same call.
                Legacy parameters will be removed in a future release.

            .. note::
                - When `columns` is None and `values` is None, clicks the first row
                - `click_cell` specifies which column cell to click (by column name)
                - `checkbox` parameter only works with checkbox columns
                - `radio_input` parameter only works with radio button columns
                - Use `match_all=True` to interact with all rows matching the filter criteria

            :return: None
            """

        self.__poui.ClickTable(first_column, second_column, first_content, second_content, table_number, itens,
                               click_cell, checkbox, radio_input, columns, values, match_all, icon_class)

    def ClearTableSelection(self, table_number=1, selection_type='all'):
        """
        Removes selected rows from THF/Kendo table selection.

        :param table_number: Table position when multiple tables exist on screen. - **Default:** 1
        :type table_number: int
        :param selection_type: Selection type to clear. Available values: 'checkbox', 'radio', 'all'. - **Default:** 'all'
        :type selection_type: str

        :return: True if selection was cleared before timeout, otherwise False.
        :rtype: bool

        Usage:

        >>> oHelper.ClearTableSelection()
        >>> oHelper.ClearTableSelection(table_number=2)
        >>> oHelper.ClearTableSelection(selection_type='radio')
        >>> oHelper.ClearTableSelection(selection_type='checkbox')
        """
        return self.__poui._clear_table_selection(table_number=table_number, selection_type=selection_type)


    def CheckResult(self, field=None, user_value=None, po_component='po-input', position=1,
                    grid=False, line=1, grid_number=1):
        """
        Checks if a field has the value the user expects.

        :param field: The field or label of a field that must be checked.
         For a nameless column (e.g. colored status), leave it empty and select the column with ``position``
         ex: CheckResult(field="", user_value="Red", grid=True, position=1)
        :type field: str
        :param user_value: The value that the field is expected to contain.
        :type user_value: str
        :param po_component:  POUI component name that you want to check content on screen. Ignored when ``grid`` is True. - **Default:** 'po-input'
        :type po_component: str
        :param position: Which occurrence of the column to use when the grid has more than one column
         with the same label (including nameless columns), 1-based. - **Default:** 1
        :type position: int
        :param grid: Boolean if this is a grid field or not. - **Default:** False
        :type grid: bool
        :param line: Grid line that contains the column field to be checked, 1-based. - **Default:** 1
        :type line: int
        :param grid_number: Grid number of which grid should be checked when there are multiple grids on the same screen, 1-based. - **Default:** 1
        :type grid_number: int

        .. note::
            When ``grid`` is True the check is **queued**, not evaluated immediately.
            Call :func:`LoadGrid` afterwards to run the queued grid checks.

        Usage:

        >>> # Calling method to check a value of a field:
        >>> oHelper.CheckResult("Código", "000001", 'po-input')
        >>> #-----------------------------------------
        >>> # Calling method to check a field that is on the first line of a grid:
        >>> oHelper.CheckResult("Código", "000001", grid=True, line=1)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to check a field on the second line of the second grid of the screen:
        >>> oHelper.CheckResult("Pedido", "000001", grid=True, line=2, grid_number=2)
        >>> oHelper.LoadGrid()
        >>> #-----------------------------------------
        >>> # Calling method to check the 2nd column that shares the same label:
        >>> oHelper.CheckResult("Valor", "100,00", grid=True, line=1, position=2)
        >>> oHelper.LoadGrid()

        """
        self.__poui.CheckResult(field, user_value, po_component, position, grid, line, grid_number)

    def LoadGrid(self):
        """
        Runs all the queued grid actions (input and check) and empties the queues.

        Must be called after ``CheckResult`` (and ``SetValue``) calls that set ``grid=True``.

        Usage:

        >>> # After CheckResult:
        >>> oHelper.CheckResult("Código", "000001", grid=True, line=1)
        >>> oHelper.LoadGrid()
        """
        self.__poui.LoadGrid()

    def GetUrl(self, url):
        """
        Loads a web page in the current browser session.
        :param url:
        :type url: str
        """
        self.__poui.get_url(url)

    def POtabs(self, label=''):
        """
        Clicks on a Label in po-tab.
        https://po-ui.io/documentation/po-tabs

        :param label: The tab label name
        :type label: str

        >>> # Call the method:
        >>> oHelper.POTabs(label='Test')
        :return: None
        """
        self.__poui.POTabs(label)

    def InputByLocator(self, selector='', locator=None, value=''):
        """

        .. note::
            Necessary import "By" class in the script: from tir.technologies.core.base import By

        .. note::
            For more information check this out: https://selenium-python.readthedocs.io/locating-elements.html

        .. warning::
            Use only in cases where it is not possible to use a label or name attribute.
            Any interface change can directly impact the script. Evaluate the possibility of changing the interface
            before using these methods in the script.

        :param selector: The type of selector to use (e.g., 'css', 'xpath', 'id').
        :type selector: str
        :param locator: The locator expression to identify the element. (e.g., By.CSS_SELECTOR, By.ID)
        :type locator: str
        :param value: The value to be used (e.g., for input or interaction).
        :type value: str

        Usage:

        >>> # Call the method:
        >>> oHelper_Poui.InputByLocator(selector='[p-label="PO Select"] [class="po-field-container-content"] > select', locator=By.CSS_SELECTOR, value='Option 2')
        :return: None
        """
        return self.__poui.filling_input_by_locator(selector, locator, value, shadow_root=False)

    def ClickByLocator(self, selector='', locator=None, right_click=False):
        """

        .. note::
            Necessary import "By" class in the script: from tir.technologies.core.base import By

        .. note::
            For more information check this out: https://selenium-python.readthedocs.io/locating-elements.html

        .. warning::
            Use only in cases where it is not possible to use a label or name attribute.
            Any interface change can directly impact the script. Evaluate the possibility of changing the interface
            before using these methods in the script.

        :param selector: The type of selector to use (e.g., 'css', 'xpath', 'id').
        :type selector: str
        :param locator: The locator expression to identify the element. (e.g., By.CSS_SELECTOR, By.ID)
        :type locator: str
        :param right_click: Perform a right-click action if True (default is False).
        :type right_click: bool

        Usage:

        >>>  # Call the method:
        >>> oHelper_Poui.ClickByLocator(selector='.po-page-header-actions > po-button:nth-child(1) > button:nth-child(1)', locator=By.CSS_SELECTOR)
        :return: None
        """
        return self.__poui.click_by_locator(selector, locator, right_click, shadow_root=False)

    def ClickIcon(self, label='', class_name='', position=1):
        """

        Click on the POUI Icon by label, class_name or both.
        https://po-ui.io/guides/icons

        :param label: The tooltip name for icon
        :type label: str
        :param class_name: The POUI class name for icon
        :type class_name: str
        :param position:
        :type position: int
        :return: None

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickIcon(label='Delete')
        >>> oHelper.ClickIcon(class_name='po-icon po-icon-delete')
        >>> oHelper.ClickIcon(label='Delete', class_name='po-icon po-icon-delete')
        """
        self.__poui.click_icon(label, class_name, position)

    def ClickAvatar(self, position=1):
        """

        Click on the POUI Profile Avatar icon.
        https://po-ui.io/documentation/po-avatar

        :param position: - **Default:** 1
        :type position: int

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickAvatar(position=1)
        >>> oHelper.ClickAvatar()
        """
        self.__poui.click_avatar(position)

    def ClickPopup(self, label):
        """Click on the POUI Profile Avatar icon.
        https://po-ui.io/documentation/po-popup

        :param label:
        :type label: str

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickPopup(label="Popup Item")
        >>> oHelper.ClickPopup()
        """
        self.__poui.click_popup(label)

    def WaitShow(self, string, timeout=None, throw_error = True):
        """
        Search string that was sent and wait show the elements.

        :param itens: String that will hold the wait.
        :type string: str
        :param timeout: Timeout that wait before return.
        :type timeout: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.WaitShow("Processing")
        """
        self.__poui.WaitShow(string, timeout, throw_error)

    def WaitProcessing(self, itens, timeout=None):
        """
        Uses WaitShow and WaitHide to Wait a Processing screen

        :param itens: List of itens that will hold the wait.
        :type itens: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.WaitProcessing("Processing")
        """
        self.__poui.WaitProcessing(itens, timeout)

    def ClickCheckBox(self, label):
        """
        ClickChecKBox to check or uncheck box selectors
        https://po-ui.io/documentation/po-checkbox

        :param label: The CheckBox label
        :type label: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.ClickCheckBox("Processing")
        """
        self.__poui.click_checkbox(label)

    def IfExists(self, string='', timeout=5):
        """
        Returns True if element exists in timeout or return False if not exist.
        :param string: String that will hold the wait.
        :type string: str
        :param timeout: Timeout that wait before return.
        :type timeout: str
        Usage:
        >>> # Calling the method:
        >>> exist = oHelper.IfExists("Aviso", timeout=10)
        >>> if oHelper.IfExists("Aviso", timeout=10):
        >>>     print('Found!')
        """
        return self.__poui.WaitShow(string, timeout, throw_error=False)
    
    def ClickLookUp(self, label='', search_value=''):
        """
        Component used to open a search window with a table that lists data from a service.
        https://po-ui.io/documentation/po-lookup

        :param label: field from lookup input
        :type label: str
        :param search_value: Value to input in search field
        :type search_value: str
        :return: None

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickLookUp("Base de Atendimento", "006TE - PLS_08")
        >>> oHelper.ClickLookUp("Base de Atendimento")

        """
        self.__poui.click_look_up(label, search_value)

    def ClickLink(self, text='', href='', position=1, contains=False):
        """
        Click a PO UI link (po-link) element.

        Locate a link element inside PO UI components and perform a click on it. The search can use the
        visible link text and/or the element's `href` attribute. When multiple elements match, the
        `position` parameter selects which occurrence to click (1-based).

        **Parameters**

        :param text: Visible text of the link to click. If empty, text matching is ignored.
        :type text: str
        :param href: Destination URL (`href` attribute) to match. Can be a relative or absolute URL.
        :type href: str
        :param position: 1-based index of the occurrence to click when several elements match - Default: 1
        :type position: int
        :param contains: If False (default) the method requires an exact match of `text` or `href`;
            If True the method accepts a substring match.
        :type contains: bool

        **Behavior**

        - If only `text` is provided, matching is performed on the element's visible text.
        - If only `href` is provided, matching is performed solely on the `href` attribute.
        - If both `text` and `href` are provided, the method filters first by visible text, then by the destination URL (`href`).

        **Returns**

        :return: None

        **Examples**

        >>> # Click by visible text
        >>> oHelper.ClickLink('PO Link')

        >>> # Click by href
        >>> oHelper.ClickLink(href='https://po-ui.io')

        >>> # Click the second link whose visible text contains 'More'
        >>> oHelper.ClickLink(text='Link', position=2, contains=True)

        See also: https://po-ui.io/documentation/po-link?view=web
        """
        self.__poui._click_link(text=text, href=href, position=position, contains=contains)

    def ClickSwitch(self, label='', value=True, position=1):
        """

        Click on POUI Switch component
        https://po-ui.io/documentation/po-switch

        :param label: field from lookup input
        :type: str
        :param position: Position which duplicated element is located. - **Default:** 1
        :type position: int

        Usage:
        >>> # Call the method:
        >>> oHelper.ClickSwitch(label='Codigo')
        >>> oHelper.ClickSwitch(label='Ativo', position=2)
        >>> oHelper.ClickSwitch(label='Ver Sld Alt', value=False)

        """

        self.__poui.click_switch(label=label, value=value, position=position)

    def Program(self, program_name: str = '', module: str = ''):
        """
        Method that sets the program in the initial menu search field.

        .. note::
            Only used when the Initial Program is the module Ex: SIGAFAT.

        :param program_name: The program name
        :type program_name: str
        :param module: Module name that will be selected in the "Change module" dialog after choosing the routine. If not provided and the dialog appears, the first available module will be selected. - **Default:** "" (empty string)
        :type module: str

        Usage:

        >>> # Calling the method:
        >>> oHelper.Program("MATA020")
        >>> oHelper.Program("CRDA200", module="CRD")
        """
        self.__poui.Program(program_name=program_name, module=module)
    

    def ClickDropdown(self, label='', subitems='', position=1):
        """
        Clicks on a POUI Dropdown component and optionally selects a subitem.
        https://po-ui.io/documentation/po-dropdown

        :param label: The dropdown button label
        :type label: str
        :param subitems: The subitem text to click after opening the dropdown - **Default:** ''
        :type subitems: str
        :param position: Position which element is located - **Default:** 1
        :type position: int

        Usage:

        >>> # Call the method:
        >>> oHelper.ClickDropdown(label='Actions', subitems='Edit')
        >>> oHelper.ClickDropdown(label='Ações de registro')
        """
        self.__poui._click_dropdown(label, subitems, position)


    def FilterBrowse(self, filters: List[Dict[str, Any]]):
        """
        Fills out the POUI filter kendo-grid/browse component with the provided filters.

        :param filters: List containing a dictionary with field labels as keys and filter values as values.
        :type filters: list[dict[str, str]]

        Usage:

        >>> # Call the method:
        >>> filters = [
        ...     {
        ...         'Filial': 'D MG 01',
        ...         'Cod Grupo': 'SQA2'
        ...     }
        ... ]
        >>> oHelper.FilterBrowse(filters)

        >>> # Lookup field with several columns: the value is a dict of column/value pairs
        >>> filters = [
        ...     {
        ...         'Asset': {'Asset Code': 'ATF_APT001', 'Item': '0003'}
        ...     }
        ... ]
        >>> oHelper.FilterBrowse(filters)

        >>> # po-multiselect field with a single value (text)
        >>> oHelper.FilterBrowse([{'Status': 'Em andamento'}])

        >>> # po-multiselect field with one or more values (list): only the requested options stay marked
        >>> oHelper.FilterBrowse([{'Status': ['Nao iniciado', 'Em andamento']}])

        >>> # po-multiselect field with all options marked: pass the Select all item text (text only, not in a list)
        >>> oHelper.FilterBrowse([{'Status': 'Selecionar todos'}])

        A dict value is only supported for lookup fields. For any other field type, an error (log_error) is raised.

        A list value is only supported for po-multiselect fields. For po-input, po-datepicker and po-select fields
        an error (log_error) is raised. A thf-lookup field keeps its current behavior with a list.

        For po-select and po-multiselect fields the option is chosen by the equal text first and, if there is none,
        by the text that starts with the value. The texts passed (field label, values and the Select all text) must
        be in the language of the screen.

        This method does not change the filter Operator. The field type depends on the Operator shown next to it
        (e.g. a field is a po-multiselect with 'Iguais a' and a po-select with 'Igual'), so the field is filled as
        it appears in the panel.
        """
        self.config._flag_is_new_browse = True
        self.__poui._set_browse_filters(filters)

    def RemoveBrowseFilters(self):
        """
        Cleans the THF Browse: deselects the table rows, removes all active filters
        (kendo-grid) and clears the Browse search input.

        If no po-table/kendo-grid is found on the screen (e.g. a classic Webapp
        Browse), a warning is logged and the method returns, without failing the
        test case.

        Usage:

        >>> # Call the method:
        >>> oHelper.RemoveBrowseFilters()
        """
        self.__poui._clear_browse(require_grid=False)

    def ClickLookUpThf(self, label: str, search_value: Union[str, Dict[str, str]], search_column: str = '', position: int = 1) -> None:
        """
        Click on THF (Totvs Lookup Field) advanced lookup to search and select a value.
        
        This method automates the THF lookup workflow. Without search_column, a str value is only typed in the
        field and the first item of the suggestion list is selected. With search_column, or with a dict value,
        the advanced search dialog is used to search and select the desired record.
        
        Workflow:
        A str without search_column (quick fill, no advanced search):
        1. Fills the lookup input field with search_value
        2. Selects the first item of the list
        
        A str with search_column, or a dict (advanced search):
        1. Clicks on the lookup input field
        2. Triggers the advanced search dialog
        3. Selects the column of the search filter at the top (the search_column, or the first key of the dict)
        4. Fills the search input with the value of that column (the first value of the dict)
        5. Clicks the search icon
        6. Looks for the row that matches all the column/value pairs, loading more results when needed
        7. Marks the radio button of that row
        8. Confirms the selection by clicking the Select button
        
        :param label: The label or name of the lookup field to interact with. Must match the field label visible on the screen.
        :type label: str
        :param search_value: The value to search for, as a str or a dict.
                             A str with search_column performs the advanced search, equivalent to a dict with a single pair.
                             A str without search_column only fills the field and selects the first item of the list, without advanced search.
                             A dict maps column names to values: the first pair filters the advanced search and all pairs select the row.
        :type search_value: str or dict[str, str]
        :param search_column: Optional column name to apply filter before searching. If empty, no column filter is applied. Use when you need to restrict search to a specific column. Ignored when search_value is a dict. - **Default:** '' (empty string)
        :type search_column: str
        :param position: Position of the field when multiple fields with the same label exist on the same screen. 1-based indexing. - **Default:** 1
        :type position: int
        
        :return: None
        :rtype: None
        
        Usage:
        
        >>> # Simple lookup - search by value only
        >>> oHelper.ClickLookUpThf(label='Supplier', search_value='ABC123')
        
        >>> # Lookup with column filter - search in specific column
        >>> oHelper.ClickLookUpThf(label='Product', search_value='Widget', search_column='Code')
        
        >>> # Lookup at specific position - when multiple fields have same label
        >>> oHelper.ClickLookUpThf(label='Item', search_value='Item1', position=2)
        
        >>> # Complex example - filtered search at specific position
        >>> oHelper.ClickLookUpThf(label='Customer', search_value='Acme Corp', search_column='Name', position=1)

        >>> # Multi-column lookup - the first pair filters the search, all pairs select the row
        >>> oHelper.ClickLookUpThf(label='Asset', search_value={'Asset Code': 'ATF_APT001', 'Item': '0003'})

        >>> # A str with search_column is equivalent to a dict with a single pair
        >>> oHelper.ClickLookUpThf(label='Asset', search_value='ATF_APT001', search_column='Asset Code')
        >>> oHelper.ClickLookUpThf(label='Asset', search_value={'Asset Code': 'ATF_APT001'})

        >>> # A str without search_column only fills the field and picks the first item of the list (no advanced search)
        >>> oHelper.ClickLookUpThf(label='Asset', search_value='ATF_APT001')
        
        :raises Exception: If the lookup field is not found or interaction fails. Error details will be logged.
        """
        self.__poui.click_look_up_thf(label, search_value, search_column, position)

    def ClickRadio(self, label: str, active: bool = True, position: int = 1):
        """
        Clicks on a POUI radio button (po-radio) until it reaches the desired state.

        The method locates the radio element by its visible label text and interacts
        with it until the element matches the expected active/inactive state.

        :param label: The visible label text of the radio button to interact with.
        :type label: str
        :param active: Desired state of the radio button.
                       ``True`` succeeds when the radio is selected.
                       ``False`` succeeds when the radio is not selected. - **Default:** True
        :type active: bool
        :param position: 1-based position when multiple radio buttons share the same label. - **Default:** 1
        :type position: int

        Usage:

        >>> # Select a radio button by label:
        >>> oHelper.ClickRadio("Ativo")
        >>> #-----------------------------------------
        >>> # Deselect a radio button:
        >>> oHelper.ClickRadio("Ativo", active=False)
        >>> #-----------------------------------------
        >>> # Select the second radio button with the same label:
        >>> oHelper.ClickRadio("Tipo", position=2)
        """
        self.__poui.click_radio(label=label, active=active, position=position)

    def CheckToaster(self, message: str = '', support_message: str = '', contains: bool = False,
                     click_action: bool = False, click_close: bool = False):
        """
        Checks a POUI Toaster by its message and/or support message and, optionally, clicks its action
        button or closes it.
        https://po-ui.io/documentation/po-toaster

        Waits (up to the time_out of the config) for a visible toaster whose texts match the informed ones,
        anywhere on the screen. Toasters with other texts are ignored while it waits. The texts are
        compared ignoring upper/lower case and white spaces. At least one of message and support_message
        must be informed; the one left empty is not checked. If no toaster matches until the time_out, the
        test fails showing the expected and the found text (limited to 30 characters each), or saying that
        the toaster was not found when there is no toaster on the screen.

        :param message: Toaster message (main text) expected. - **Default:** ''
        :type message: str
        :param support_message: Toaster support message expected. - **Default:** ''
        :type support_message: str
        :param contains: If False, the texts must be equal. If True, the found text must contain the expected text. - **Default:** False
        :type contains: bool
        :param click_action: Clicks on the toaster action button, whatever its text. - **Default:** False
        :type click_action: bool
        :param click_close: Clicks on the toaster close button until the toaster disappears. - **Default:** False
        :type click_close: bool

        Usage:

        >>> # Checks the message of the toaster:
        >>> oHelper.CheckToaster(message="Record saved")
        >>> # Checks the message and the support message:
        >>> oHelper.CheckToaster(message="Error", support_message="Check the Code field")
        >>> # Checks only the support message:
        >>> oHelper.CheckToaster(support_message="Check the Code field")
        >>> # Checks only part of the message:
        >>> oHelper.CheckToaster(message="saved", contains=True)
        >>> # Checks the toaster and clicks on its action button:
        >>> oHelper.CheckToaster(message="Record deleted", click_action=True)
        >>> # Checks and closes the toaster:
        >>> oHelper.CheckToaster(message="Record saved", click_close=True)
        """
        self.__poui.check_toaster(message=message, support_message=support_message, contains=contains,
                                  click_action=click_action, click_close=click_close)
