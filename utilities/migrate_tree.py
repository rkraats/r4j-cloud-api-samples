from api import cloud_jira_helper, cloud_r4j_helper
from api.cloud.r4j_helper import try_extend_error_message_with_response_object
from report.log_and_report import write_logging_error, write_logging_server_response, write_logging_simple_message
from utilities import cloud_functions


def compare_with_existing_folders_in_jira_cloud(cloud_issue_folders, data_center_tree_folders):
    cloud_tree_issue_folders = []
    cloud_existing_folders = []
    for tree_folder in data_center_tree_folders:
        cloud_issue_folder = [issue_folder for issue_folder in cloud_issue_folders
                              if issue_folder["summary"] == tree_folder["summary"]]
        if len(cloud_issue_folder) > 0:
            cloud_tree_issue_folders.append({"issue_key": cloud_issue_folder[0]["issue_key"],
                                             "summary": tree_folder["summary"], "level": tree_folder["level"],
                                             "dc_folder_id": tree_folder["id"], "dc_parent_id": tree_folder["parent"]})
            cloud_issue_folders.remove(cloud_issue_folder[0])
            cloud_existing_folders.append(tree_folder)
    for existing_folder in cloud_existing_folders:
        data_center_tree_folders.remove(existing_folder)
    return cloud_tree_issue_folders


def create_issue_folders_in_cloud(project_key, data_center_tree_folders, dry_run):
    project_id = cloud_jira_helper.get_project_by_project_id_or_key(project_key).json()["id"]
    response = cloud_r4j_helper.get_folder_issue_type()
    folder_issue_type = response.json()["folderIssueType"]
    write_logging_simple_message("Search for existing issue folders in Jira cloud")
    cloud_issue_folders = cloud_functions.get_cloud_issue_folders(project_key, folder_issue_type)
    cloud_tree_issue_folders = \
        compare_with_existing_folders_in_jira_cloud(cloud_issue_folders, data_center_tree_folders)
    if len(data_center_tree_folders) != 0:
        write_logging_simple_message(f"Starting Cloud issue folders creation for {len(data_center_tree_folders)} folders")
    else:
        write_logging_simple_message("\tCloud issue folders already created")

    if len(data_center_tree_folders) != 0 and dry_run:
        for index, folder in enumerate(data_center_tree_folders):
            cloud_tree_issue_folders.append(
                {"issue_key": index, "summary": folder["summary"], "level": folder["level"],
                 "dc_folder_id": folder["id"], "dc_parent_id": folder["parent"]})
            message = f"\tCreated {index} issue folder with the summary: {folder['summary']}"
            write_logging_simple_message(message)
        return cloud_tree_issue_folders

    for folder in data_center_tree_folders:
        issue_description = folder["description"] if "description" in folder.keys() else ""
        response = cloud_jira_helper.create_issue(project_id, int(folder_issue_type), folder["summary"],
                                                  dry_run=dry_run, issue_description=issue_description)
        if response is not None:
            if response.status_code == 201:
                created_issue = response.json()
                cloud_tree_issue_folders.append(
                    {"issue_key": created_issue["key"], "summary": folder["summary"], "level": folder["level"],
                     "dc_folder_id": folder["id"], "dc_parent_id": folder["parent"]})
                message = f"Created {created_issue['key']} issue folder with the summary: {folder['summary']}"
                write_logging_server_response(response, message)
            else:
                message = f"ISSUE CREATION ERROR: Cannot possible to create issue folder with the summary: " \
                          f"{folder['summary']} and level: {folder['level']}"
                write_logging_server_response(response, message, True, ConnectionError)
    return cloud_tree_issue_folders


def replace_data_center_folders_by_issue_in_jira_cloud(project_key, tree_items_list, dry_run):
    data_center_tree_folders = [folder for folder in tree_items_list if "is_folder" in folder.keys() and folder["is_folder"] == True]
    if len(data_center_tree_folders) != 0:
        cloud_tree_issue_folders = create_issue_folders_in_cloud(project_key, data_center_tree_folders, dry_run)

        # Update issue key and summary in tree_items_list
        for folder in cloud_tree_issue_folders:
            for index, item in enumerate(tree_items_list):
                if "id" in item and item["id"] == folder["dc_folder_id"]:
                    tree_items_list[index]["issue_key"] = folder["issue_key"]
                    break


def create_list_of_parents(tree_items_list):
    parents = []
    for data in tree_items_list:
        if {"id": data['parent']} not in parents:
            parents.append({"id": data['parent']})
    
    # Set root information
    index = parents.index({"id": -1}) 
    parents[index]['level'] = 0

    # Set the parents summary for better logging
    for data in tree_items_list:
        try:
            index = parents.index({"id": data['id'] if 'id' in data else data['issue_key']}) 
            parents[index]['summary'] = data['summary']
            parents[index]['level'] = data['level']
            parents[index]['issue_key'] = data['issue_key']
        except ValueError:
            # Not a parent
            pass
    return parents


def create_root_children_on_cloud(project_key, child_list, dry_run):
    response = cloud_r4j_helper.\
                    add_existing_items_to_a_tree_by_parent_id_and_items(project_key, parent_id=-1,
                                                                        items=child_list, dry_run = dry_run)
    if response is not None:
        if response.status_code == 200:
            message = f"Successfully added {len(child_list)} child items to root folder"
            write_logging_server_response(response, message)
        else:
            message = try_extend_error_message_with_response_object(
                response, "CREATE ROOT TREE ITEMS ERROR - Error add child items to root folder")
            write_logging_server_response(response, message, True, ConnectionError)


def create_children_items_on_cloud(project_key, parent, child_list, dry_run, ignore_missing_issues):
    response = cloud_r4j_helper.\
                    add_existing_items_to_a_tree_by_parent_id_and_items(project_key, jira_issue_key=parent["issue_key"],
                                                                        items=child_list, dry_run= dry_run)
    if response is not None:
        if response.status_code == 200:
            prefix = ""
            for i in range(parent['level']):
                prefix = prefix + "  "
            message = f"{prefix}Succesfully added {len(child_list)} child items to folder {parent['issue_key']} - {parent['summary']} (level: {parent['level']})"
            write_logging_server_response(response, message)
        else:
            message = try_extend_error_message_with_response_object(
                response, f"CREATE TREE ITEMS ERROR - Error adding child items to {parent['issue_key']} - {parent['summary']} (level: {parent['level']})")
            if ignore_missing_issues:
                write_logging_error(message)
            else:
                write_logging_server_response(response, message, True, ConnectionError)

def make_iterable_batch(iterable, n=1):
    l = len(iterable)
    for ndx in range(0, l, n):
        yield iterable[ndx:min(ndx + n, l)]

def migrate_data_center_tree_to_cloud(project_key, tree_items_list, dry_run, ignore_missing_issues):
    replace_data_center_folders_by_issue_in_jira_cloud(project_key, tree_items_list, dry_run)
    parents = create_list_of_parents(tree_items_list)  
    height = max([parent["level"] for parent in parents])

    write_logging_simple_message(f"Tree migration from Jira Data Center to Jira Cloud started. Max level: {height}")
    for level in range(0, height + 1):
        level_parents = [parent for parent in parents if parent["level"] == level]
        for parent in level_parents:
            child_list = [{"jiraIssueKey": child["issue_key"], "position": child["position"]}
                          for child in tree_items_list if child["parent"] == parent['id']]
            child_list = sorted(child_list, key=lambda x: x["position"])
            for child_list_batch in make_iterable_batch(child_list, 50):
                if parent["id"] == -1:
                    create_root_children_on_cloud(project_key, child_list_batch, dry_run)
                else:
                    create_children_items_on_cloud(project_key, parent, child_list_batch, dry_run, ignore_missing_issues)
