ROOT_ITEM = {'issue_key': -1, 'level': 1}

def read_and_process_tree_items(data_input, _data_output, level=1):
    root = data_input["id"]

    position_increment = 0
    for folder in data_input["folders"]:
        data_folders = {"id": folder["id"], "summary": folder["name"], "description": folder["description"], "folders": folder["folders"], "issues": folder["issues"]}

        if "absolutePosition" in folder:
            position = folder["absolutePosition"]
        else:
            position = folder["position"]
            position_increment = position_increment + 1

        _data_output.append({"parent": root, "id": folder["id"], "summary": folder["name"], "description": folder["description"], "position": position,
                             "level": level, "is_folder": True})
        read_and_process_tree_items(data_folders, _data_output, level + 1)

    for issue in data_input["issues"]:
        if "absolutePosition" in issue:
            position = issue["absolutePosition"]
        else:
            position = issue["position"] + position_increment

        if "childReqs" in issue.keys() and len(issue["childReqs"]["childReq"]) != 0:
            data_issue = {"id": issue["key"], "folders": [], "issues": issue["childReqs"]["childReq"]}
            _data_output.append({"parent": root, "issue_key": issue["key"], "summary": issue["summary"],
                                 "position": position, "level": level, "is_folder": False})
            read_and_process_tree_items(data_issue, _data_output, level + 1)
        else:
            _data_output.append({"parent": root, "issue_key": issue["key"], "summary": issue["summary"],
                                 "position": position, "level": level, "is_folder": False})


def sort_children_items(parent, tree_items_list):
    sorted_list = []
    children_list = [item for item in tree_items_list
                     if item["parent"] == parent["id"] and item["level"] == parent["level"]]
    children_list_positions = [child["position"] for child in children_list]
    for child_position in sorted(children_list_positions):
        for child in children_list:
            if child["position"] == child_position:
                sorted_list.append(child)
                break
    return sorted_list


def deep_order_tree(child_list, tree_items_list, deep_tree_items_list):
    for child in child_list:
        deep_tree_items_list.append(child)
        children_list = sort_children_items(
            {"issue_key": child['issue_key'], "id": child['id'] if 'id' in child else child['issue_key'], "level": child['level']+1}, tree_items_list)
        deep_order_tree(children_list, tree_items_list, deep_tree_items_list)


def sort_deep_order_tree(tree_items_list):
    deep_tree_items_list = []
    root = {'issue_key': -1, 'level': 1, 'id': -1}
    root_children = sort_children_items(root, tree_items_list)
    deep_order_tree(root_children, tree_items_list, deep_tree_items_list)
    return deep_tree_items_list
