import { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  View,
} from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { api } from './api';
import { Btn, Card, Field, Screen, Title } from './screens';

const C = { accent: '#0b5fff', muted: '#6b7280', ink: '#111827', line: '#e5e7eb' };

export function HrmsExpenseListScreen({ navigation }) {
  const [rows, setRows] = useState([]);
  const [busy, setBusy] = useState(true);
  const load = useCallback(() => {
    setBusy(true);
    api
      .hrmsDailyExpenses()
      .then(setRows)
      .catch((e) => Alert.alert('Error', e.message))
      .finally(() => setBusy(false));
  }, []);
  useEffect(() => {
    const unsub = navigation.addListener('focus', load);
    return unsub;
  }, [navigation, load]);
  return (
    <Screen>
      <Title>Daily expenses</Title>
      <Btn label="Add expense + GST bill photo" onPress={() => navigation.navigate('HrmsExpenseAdd')} />
      {busy ? <ActivityIndicator color={C.accent} /> : null}
      {rows.map((row) => (
        <Card key={row.id}>
          <Text style={styles.head}>
            {row.date} · {row.site_name}
          </Text>
          <Text style={styles.muted}>
            {row.employee_name} ({row.employee_code}) · ₹{row.total_amount}
          </Text>
          {row.lines.map((line) => (
            <Text key={line.id} style={styles.line}>
              {line.category_label}: {line.item_name} — ₹{line.amount}
              {line.gst_bill_url ? ' · bill attached' : ''}
            </Text>
          ))}
        </Card>
      ))}
    </Screen>
  );
}

export function HrmsExpenseAddScreen({ navigation }) {
  const [meta, setMeta] = useState(null);
  const [siteId, setSiteId] = useState('');
  const [employeeId, setEmployeeId] = useState('');
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [category, setCategory] = useState('other');
  const [itemName, setItemName] = useState('');
  const [amount, setAmount] = useState('');
  const [quantity, setQuantity] = useState('1');
  const [unit, setUnit] = useState('');
  const [remark, setRemark] = useState('');
  const [hasGst, setHasGst] = useState(false);
  const [gstBillNo, setGstBillNo] = useState('');
  const [vendorName, setVendorName] = useState('');
  const [vendorGstin, setVendorGstin] = useState('');
  const [taxable, setTaxable] = useState('');
  const [gstRate, setGstRate] = useState('');
  const [gstAmount, setGstAmount] = useState('');
  const [bill, setBill] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api
      .hrmsExpenseMeta()
      .then((m) => {
        setMeta(m);
        if (m.my_employee) {
          setEmployeeId(String(m.my_employee.id));
          if (m.my_employee.default_site_id) {
            setSiteId(String(m.my_employee.default_site_id));
          }
        }
        if (m.categories?.length) {
          setCategory(m.categories[0].value);
        }
      })
      .catch((e) => Alert.alert('Error', e.message));
  }, []);

  const applyPickerResult = (result) => {
    if (result.canceled || !result.assets?.length) return;
    const asset = result.assets[0];
    setBill({
      uri: asset.uri,
      name: asset.fileName || `gst_bill_${Date.now()}.jpg`,
      type: asset.mimeType || 'image/jpeg',
    });
  };

  const takePhoto = async () => {
    const perm = await ImagePicker.requestCameraPermissionsAsync();
    if (!perm.granted) {
      Alert.alert('Camera', 'Allow camera access in Settings to photograph GST bills.');
      return;
    }
    applyPickerResult(
      await ImagePicker.launchCameraAsync({
        quality: 0.72,
        allowsEditing: false,
      }),
    );
  };

  const pickGallery = async () => {
    const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!perm.granted) {
      Alert.alert('Gallery', 'Allow photo library access to attach a GST bill image.');
      return;
    }
    applyPickerResult(
      await ImagePicker.launchImageLibraryAsync({
        quality: 0.85,
        allowsEditing: false,
        mediaTypes: ImagePicker.MediaTypeOptions.Images,
      }),
    );
  };

  const submit = async () => {
    if (!siteId || !employeeId || !itemName.trim() || !amount.trim()) {
      Alert.alert('Missing fields', 'Site, employee, item name, and amount are required.');
      return;
    }
    if (hasGst && !gstBillNo.trim() && !bill) {
      Alert.alert('GST bill', 'Enter bill number or take / pick a bill photo.');
      return;
    }
    setBusy(true);
    try {
      const form = new FormData();
      form.append('site_id', siteId);
      form.append('employee_id', employeeId);
      form.append('date', date);
      form.append('category', category);
      form.append('item_name', itemName.trim());
      form.append('amount', amount.trim());
      form.append('quantity', quantity.trim() || '1');
      if (unit) form.append('unit', unit);
      if (remark) form.append('remark', remark);
      form.append('has_gst_bill', hasGst ? 'true' : 'false');
      if (hasGst) {
        if (gstBillNo.trim()) form.append('gst_bill_number', gstBillNo.trim());
        if (vendorName.trim()) form.append('vendor_name', vendorName.trim());
        if (vendorGstin.trim()) form.append('vendor_gstin', vendorGstin.trim());
        if (taxable.trim()) form.append('taxable_amount', taxable.trim());
        if (gstRate.trim()) form.append('gst_rate', gstRate.trim());
        if (gstAmount.trim()) form.append('gst_amount', gstAmount.trim());
        if (bill) {
          form.append('gst_bill_file', bill);
        }
      }
      await api.hrmsSubmitDailyExpense(form);
      Alert.alert('Saved', 'Daily expense recorded.', [
        { text: 'OK', onPress: () => navigation.goBack() },
      ]);
    } catch (e) {
      Alert.alert('Error', e.message);
    } finally {
      setBusy(false);
    }
  };

  if (!meta) {
    return (
      <View style={{ flex: 1, justifyContent: 'center' }}>
        <ActivityIndicator color={C.accent} />
      </View>
    );
  }

  const showEmployeePick = meta.role !== 'employee';

  return (
    <ScrollView style={{ flex: 1, backgroundColor: '#f4f6f8' }} contentContainerStyle={{ padding: 16, paddingBottom: 48 }}>
      <Title>Add daily expense</Title>
      <Text style={styles.muted}>Attach GST bill from camera or gallery (optional).</Text>
      {showEmployeePick ? (
        <Text style={styles.label}>Employee ID</Text>
      ) : null}
      {showEmployeePick ? (
        <Field value={employeeId} onChange={setEmployeeId} placeholder="Employee id from meta list" keyboard="numeric" />
      ) : (
        <Text style={styles.muted}>Employee: {meta.my_employee?.name}</Text>
      )}
      <Field label="Site ID" value={siteId} onChange={setSiteId} placeholder="Site id" keyboard="numeric" />
      <Field label="Date (YYYY-MM-DD)" value={date} onChange={setDate} />
      <Text style={styles.label}>Category value</Text>
      <Field value={category} onChange={setCategory} placeholder="e.g. kata_book, material" />
      <Field label="Item name" value={itemName} onChange={setItemName} />
      <Field label="Amount (₹)" value={amount} onChange={setAmount} keyboard="decimal-pad" />
      <Field label="Quantity" value={quantity} onChange={setQuantity} keyboard="decimal-pad" />
      <Field label="Unit" value={unit} onChange={setUnit} placeholder="kg, pcs, …" />
      <Field label="Remark" value={remark} onChange={setRemark} />
      <View style={styles.row}>
        <Text style={styles.label}>GST bill on this line</Text>
        <Switch value={hasGst} onValueChange={setHasGst} />
      </View>
      {hasGst ? (
        <>
          <Field label="GST bill / invoice no." value={gstBillNo} onChange={setGstBillNo} />
          <Field label="Vendor name" value={vendorName} onChange={setVendorName} />
          <Field label="Vendor GSTIN" value={vendorGstin} onChange={setVendorGstin} />
          <Field label="Taxable amount" value={taxable} onChange={setTaxable} keyboard="decimal-pad" />
          <Field label="GST %" value={gstRate} onChange={setGstRate} keyboard="decimal-pad" />
          <Field label="GST amount" value={gstAmount} onChange={setGstAmount} keyboard="decimal-pad" />
          <Btn label="Take bill photo (camera)" tone="secondary" onPress={takePhoto} />
          <Btn label="Choose from gallery" tone="secondary" onPress={pickGallery} />
          {bill ? (
            <Image source={{ uri: bill.uri }} style={styles.preview} resizeMode="contain" />
          ) : null}
        </>
      ) : null}
      {meta.sites?.length ? (
        <Card>
          <Text style={styles.label}>Sites (use ID above)</Text>
          {meta.sites.map((s) => (
            <Pressable key={s.id} onPress={() => setSiteId(String(s.id))}>
              <Text style={styles.pickRow}>
                {s.id} — {s.name}
              </Text>
            </Pressable>
          ))}
        </Card>
      ) : null}
      {showEmployeePick && meta.employees?.length ? (
        <Card>
          <Text style={styles.label}>Employees</Text>
          {meta.employees.slice(0, 20).map((e) => (
            <Pressable
              key={e.id}
              onPress={() => {
                setEmployeeId(String(e.id));
                if (e.default_site_id) setSiteId(String(e.default_site_id));
              }}
            >
              <Text style={styles.pickRow}>
                {e.id} — {e.emp_code} {e.name}
              </Text>
            </Pressable>
          ))}
        </Card>
      ) : null}
      {busy ? <ActivityIndicator color={C.accent} /> : <Btn label="Save expense" onPress={submit} />}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  head: { fontWeight: '700', color: C.ink, marginBottom: 4 },
  muted: { color: C.muted, marginBottom: 8 },
  line: { fontSize: 13, color: C.ink, marginTop: 4 },
  label: { fontWeight: '700', marginBottom: 6, marginTop: 8, color: C.ink },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginVertical: 8 },
  preview: { width: '100%', height: 220, marginVertical: 12, borderRadius: 8, backgroundColor: '#fff', borderWidth: 1, borderColor: C.line },
  pickRow: { paddingVertical: 6, color: C.accent },
});