use serde_json::{json, Value};

#[derive(Clone, Debug, PartialEq)]
pub struct Group {
    pub id: String,
    pub name: String,
    pub visible: bool,
    pub collapsed: bool,
}

pub fn groups<'a>(catalog: &Value, layers: impl IntoIterator<Item = &'a Value>) -> Vec<Group> {
    let mut result = Vec::new();
    if let Some(entries) = catalog.as_array() {
        for entry in entries {
            if let Some(id) = entry.get("id").and_then(Value::as_str).filter(|id| !id.is_empty()) {
                if !result.iter().any(|g: &Group| g.id == id) {
                    result.push(Group { id: id.into(), name: entry["name"].as_str().unwrap_or("Gruppo").into(),
                        visible: entry["visible"].as_bool().unwrap_or(true), collapsed: entry["collapsed"].as_bool().unwrap_or(false) });
                }
            }
        }
    }
    for layer in layers {
        if let Some(id) = layer.get("group_id").and_then(Value::as_str).filter(|id| !id.is_empty()) {
            if !result.iter().any(|g| g.id == id) {
                result.push(Group { id: id.into(), name: layer["group_name"].as_str().filter(|s| !s.is_empty()).unwrap_or("Gruppo").into(),
                    visible: layer["group_visible"].as_bool().unwrap_or(true), collapsed: false });
            }
        }
    }
    result
}

pub fn catalog(groups: &[Group]) -> Value {
    Value::Array(groups.iter().map(|g| json!({"id": g.id, "name": g.name, "visible": g.visible, "collapsed": g.collapsed})).collect())
}

pub fn next_group(groups: &[Group]) -> Group {
    let mut n = 1;
    while groups.iter().any(|g| g.id == format!("next-group-{n}")) { n += 1; }
    Group { id: format!("next-group-{n}"), name: format!("Gruppo {n}"), visible: true, collapsed: false }
}

pub fn assign(metadata: &mut Value, group: Option<&Group>) {
    if !metadata.is_object() { *metadata = json!({}); }
    metadata["group_id"] = json!(group.map_or("", |g| g.id.as_str()));
    metadata["group_name"] = json!(group.map_or("", |g| g.name.as_str()));
    metadata["group_visible"] = json!(group.is_none_or(|g| g.visible));
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn empty_and_legacy_groups_round_trip_and_keep_independent_visibility() {
        let legacy = json!({"group_id":"old", "group_name":"Vecchio", "group_visible":false});
        let mut groups = groups(&Value::Null, [&legacy]);
        groups.push(next_group(&groups));
        assert_eq!(groups.len(), 2);
        assert_eq!(super::groups(&catalog(&groups), &[legacy]), groups);
        let mut layer = json!({"lock_alpha":true});
        assign(&mut layer, Some(&groups[0]));
        assert_eq!(layer["group_visible"], false);
        assign(&mut layer, None);
        assert_eq!(layer["group_visible"], true);
        assert_eq!(layer["lock_alpha"], true);
    }
}
