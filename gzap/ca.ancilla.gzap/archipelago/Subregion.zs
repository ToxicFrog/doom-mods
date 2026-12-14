// A map subregion. Defined using the in-game logic editor, a subregion belongs
// to a specific map and has a list of prerequisites which may be keys, weapons,
// items, other maps or subregions, etc.
//
// A subregion also has a name, which is used to name the locations within it.

#namespace GZAP;
#debug off;

class ::Subregion play {
  string map;
  string name;
  ::StringSet prereqs;

  static ::Subregion Create(string name, ::Region region) {
    let subregion = new("::Subregion");
    subregion.map = region.map;
    subregion.name = name;
    subregion.prereqs = ::StringSet.Create();
    subregion.FillStartingPrereqs(region);
    region.subregions.Insert(name, subregion);
    region.subregion_names.Push(name);
    return subregion;
  }

  void FillStartingPrereqs(::Region region) {
    // If our previous region was a metaregion (i.e. enclosed in [...])
    // Or if our previous region had a metaregion as a dependency
    // We insert a dependency on that, plus all active keys not present in the
    // metaregion.
    // Otherwise, we just insert a dependency on the previous region + all of
    // our active keys.
    let apstate = ::RandoState.Get();
    ::Subregion metaregion;

    if (apstate.subregion) {
      // Is the current region a metaregion, or does the current region depend
      // on a metaregion? If so, copy that over.
      metaregion = apstate.subregion.FindMetaregion(apstate);
      if (metaregion) {
        self.prereqs.Insert("map/"..metaregion.map.."/"..metaregion.name);
      } else {
        // Otherwise just insert a dependency on the current region into the
        // new region.
        self.prereqs.Insert("map/"..apstate.subregion.map.."/"..apstate.subregion.name);
      }
    }

    foreach (k, v : apstate.GetCurrentRegion().keys) {
      // Insert all active keys *except* those covered by the metaregion, if
      // there is one.
      if (v.held && v.enabled && (!metaregion || !metaregion.prereqs.Contains("key/"..v.typename))) {
        self.prereqs.Insert("key/" .. v.typename);
      }
    }
  }

  ::Subregion FindMetaregion(::RandoState apstate) {
    if (self.name.Left(1) == "[") {
      return self;
    }
    foreach (prereq : self.prereqs.contents) {
      Array<string> tokens;
      prereq.Split(tokens, "/");
      if (tokens.Size() != 3 || tokens[0] != "map") continue;
      if (tokens[2].Left(1) == "[") {
        let region = apstate.GetRegion(tokens[1]);
        return region.subregions.GetIfExists(tokens[2]);
      }
    }
    return null;
  }

  bool HasPrereq(string prereq) const {
    return self.prereqs.Contains(prereq);
  }

  void TogglePrereq(string prereq) {
    if (self.HasPrereq(prereq)) {
      self.prereqs.Remove(prereq);
    } else {
      self.prereqs.Insert(prereq);
    }
  }

  string PrereqsAsString() const {
    string buf = "";
    foreach (k : self.prereqs.contents) {
      if (HasPrereq("key/*") && k != "key/*" && k.Left(4) == "key/") continue;
      buf.AppendFormat("%s%s", buf ? " ∧ " : "", k);
    }
    return buf;
  }

  bool IsKey(string prereq) const {
    return prereq.Left(4) == "key/";
  }
  bool IsWeaponNeed(string prereq) const {
    return prereq.Left(7) == "weapon/" && prereq.IndexOf("/need") > 0;
  }
  bool IsWeaponWant(string prereq) const {
    return prereq.Left(7) == "weapon/" && prereq.IndexOf("/want") > 0;
  }
  bool IsRegion(string prereq) const {
    return prereq.Left(4) == "map/";
  }
  bool IsFlag(string prereq) const {
    return prereq.Left(5) == "flag/";
  }

  string PrereqsAsShortString() const {
    string buf = "";
    foreach (k : self.prereqs.contents) {
      if (IsKey(k)) {
        buf.AppendFormat("%s", ::Util.GetKeyIcon(k.Mid(4), true));
      } else if (IsWeaponNeed(k)) {
        buf.AppendFormat("\c[GREEN]⚔");
      } else if (IsWeaponWant(k)) {
        buf.AppendFormat("\c[YELLOW]⚔");
      } else if (IsRegion(k)) {
        buf.AppendFormat("\c[WHITE]⯐");
      } else if (IsFlag(k)) {
        buf.AppendFormat("\c[WHITE]%s", k.Mid(5,1));
      } else {
        buf.AppendFormat("?");
      }
    }
    return buf;
  }

  void Output() {
    Array<string> prereq_list;
    foreach (k : self.prereqs.contents) prereq_list.Push(k);
    ::IPC.DefineRegion(self.map, self.name, prereq_list);
  }
}
