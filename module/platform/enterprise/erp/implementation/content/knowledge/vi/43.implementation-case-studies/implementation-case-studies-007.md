# Lập UAT từ đơn hàng đến thu tiền cùng các ngoại lệ

## 1. Mục tiêu và kết quả cần chứng minh

UAT (User Acceptance Testing) xác nhận hệ thống ERP hỗ trợ người dùng thực hiện đúng quy trình nghiệp vụ đã thống nhất. Với quy trình order-to-cash (O2C), UAT phải theo dõi được một nhu cầu bán hàng từ lúc lập đơn, kiểm tra tín dụng, giữ hàng, xuất kho, giao hàng, lập hóa đơn, xử lý trả hàng đến khi thu tiền và đối chiếu công nợ.

Một test case chỉ kiểm tra nút “Save” hoặc trạng thái chứng từ là chưa đủ. Người dùng phải chứng minh được:

- Đơn hàng đúng khách hàng, mặt hàng, số lượng, đơn giá, điều khoản và hạn mức tín dụng.
- Hàng được giữ, lấy và xuất đúng kho, vị trí, lô và kiện.
- Hai lần giao được ghi nhận đúng và không tạo giao dịch trùng khi máy quét gửi lại.
- Hóa đơn được lập từ các lần giao đủ điều kiện, đúng số lượng và giá trị.
- Trả hàng tạo đúng nhập kho và credit note, không nhân đôi khi gửi lại cùng mã.
- Thu tiền được áp dụng đúng hóa đơn và số dư còn lại đúng.
- Chi phí giao hàng, giá vốn, tồn kho và công nợ có thể đối chiếu bằng chứng từ.
- Các ngoại lệ được chặn, phê duyệt, xử lý và lưu dấu vết đúng thẩm quyền.

Trong module **ERP_IMPLEMENTATION**, bài học này sử dụng tình huống TM-08 của công ty thương mại để hướng dẫn xây dựng UAT end-to-end và các nhánh ngoại lệ. Kết quả cần có là test plan, test data, traceability, test execution log, defect log, reconciliation evidence và UAT sign-off.

Sau bài học, người học có thể:

1. Chuyển yêu cầu nghiệp vụ O2C thành scenario và test case có expected result.
2. Chuẩn bị dữ liệu, vai trò, điều kiện trước và điểm kiểm tra.
3. Thực hiện luồng đơn hàng–giao hàng–hóa đơn–trả hàng–thu tiền.
4. Kiểm thử kiểm soát tín dụng, tồn khả dụng, chống giao dịch trùng và vận tải.
5. Đối chiếu số lượng, giá trị, công nợ, tồn kho và kết quả tài chính.
6. Tách các nhánh thử độc lập khỏi ca chính để tránh cộng dồn sai dữ liệu.
7. Ghi defect, retest, regression và quyết định nghiệm thu có bằng chứng.

## 2. Phạm vi UAT và quy ước TM-08

### 2.1. Phạm vi ca chính

Ca chính kiểm thử O2C của công ty **TM01**, kho **K01**, mặt hàng **HH-08**, tháng **06/2026**. Chốt sổ lúc **23:59 ngày 30/06/2026**, theo giờ Việt Nam.

- Đơn vị tiền tệ: VND.
- Đơn vị tính HH-08: chiếc.
- Thuế, chiết khấu và chênh lệch tỷ giá của ca chính bằng 0.
- Tồn đầu kỳ, phải thu đầu kỳ và phải trả đầu kỳ của ca chính bằng 0.
- Hàng trả lại đủ điều kiện bán.
- Giá mua ban đầu: 100.000 đồng/chiếc.
- Cước mua được phân bổ theo số lượng cho toàn bộ 100 chiếc, kể cả hàng đã bán.
- Cước giao cho khách được hạch toán riêng vào chi phí bán hàng, không cộng vào giá nhập.

Mọi số tiền trong ca chính dưới đây đều là VND. Khi bảng dùng đơn vị triệu đồng, điều đó được ghi rõ.

### 2.2. Phạm vi quy trình

**Yêu cầu bán → Sales order → Credit check → ATP/reservation → Pick/pack → Delivery → AR invoice → Return/credit note → Cash receipt → Reconciliation**

Kiểm thử đầu vào mua hàng chỉ nhằm xác nhận có đủ hàng HH-08 hợp lệ để bán và không bị ảnh hưởng bởi khóa nhà cung cấp. Kiểm thử thanh toán nhà cung cấp, giao dịch nội bộ và biến thể vốn lưu động là các bài đối chứng riêng, không cộng vào kết quả O2C nếu test run không bao gồm chúng.

### 2.3. Nguyên tắc dữ liệu

- Dùng đúng mã TM-08, TM01, K01, HH-08, KH-08, NCC-08, PO-08, SO-08, DL-81, DL-82, AR-08, RT-08, CM-08 và RC-08.
- Giữ nguyên ngày, giờ, đơn vị, số lượng và giá trị của tình huống.
- Mỗi lần chạy ghi Test Run ID và snapshot/reset point.
- Các nhánh độc lập phải reset dữ liệu trước và sau; không cộng kết quả vào ca chính.
- Không tự thêm thuế, chiết khấu, FX hoặc tồn đầu kỳ vào ca chính.

## 3. Cấu trúc UAT và truy vết

### 3.1. Từ yêu cầu tới bằng chứng

Mỗi test case phải liên kết được:

Requirement → Process step → Scenario → Test case → Test data → Actual result → Evidence → Defect → Retest → Sign-off

Ví dụ, yêu cầu “không giao vượt hạn mức tín dụng” liên kết tới test case kiểm tra exposure, credit hold, người được quyền release và bằng chứng phê duyệt.

### 3.2. Thành phần của test case

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã duy nhất, ví dụ UAT-O2C-01 |
| Requirement ID | Yêu cầu nghiệp vụ được kiểm tra |
| Objective | Mục tiêu kiểm thử |
| Role | Người thực hiện |
| Preconditions | Trạng thái dữ liệu và cấu hình ban đầu |
| Test data | Mã, số lượng, đơn giá, ngày và giá trị |
| Steps | Các thao tác theo thứ tự |
| Expected result | Trạng thái và kết quả mong đợi |
| Actual result | Kết quả thực tế |
| Evidence | Document ID, log, report, timestamp |
| Status | Not Run, Pass, Fail, Blocked |
| Defect ID | Liên kết lỗi nếu có |
| Tester/Reviewer | Người chạy và người xác nhận |

### 3.3. Phân biệt test case và test run

Test case là kịch bản được thiết kế ổn định. Test run là một lần thực thi trên một snapshot cụ thể. Cùng một test case có thể có nhiều test run khi retest, regression hoặc chạy ở pháp nhân/môi trường khác.

Không ghi đè actual result của lần chạy trước. Giữ lịch sử để biết defect được phát hiện, sửa và xác minh vào thời điểm nào.

### 3.4. Trạng thái

- Not Run: chưa thực hiện.
- In Progress: đang thực hiện.
- Pass: toàn bộ expected result trọng yếu đạt và có evidence.
- Fail: kết quả thực tế khác expected result.
- Blocked: không thể thực hiện do môi trường, dữ liệu hoặc phụ thuộc.
- Retest Pass/Fail: kết quả sau khi sửa defect.

Blocked không được tính là Pass. Nếu test bị block, phải ghi nguyên nhân, owner và thời điểm chạy lại.

## 4. Vai trò và trách nhiệm trong UAT

| Vai trò | Trách nhiệm |
|---|---|
| Business Process Owner | Xác nhận quy trình, tiêu chí và quyết định chấp nhận nghiệp vụ |
| Sales Key User | Tạo đơn, kiểm tra giá, khách hàng và trạng thái bán |
| Credit Controller | Xác nhận hạn mức, exposure và release hold |
| Warehouse Key User | Reservation, pick, pack, scan, xuất và nhận hàng trả |
| Logistics Coordinator | Lịch giao, chuyến xe, cước và bằng chứng giao nhận |
| AR Accountant | Lập hóa đơn, credit note, nhận tiền và đối chiếu công nợ |
| Finance Controller | Xác nhận doanh thu, giá vốn, chi phí, AR và GL |
| ERP/Application Support | Hỗ trợ cấu hình, log, trạng thái chứng từ và điều tra lỗi |
| UAT Lead | Điều phối test, dữ liệu, defect triage và báo cáo |
| Approver | Phê duyệt ngoại lệ theo authority matrix |

Người tạo giao dịch không tự phê duyệt ngoại lệ tín dụng hoặc điều chỉnh tài chính vượt quyền. Người chạy test ghi actual result; process owner hoặc reviewer xác nhận kết quả.

## 5. Môi trường, dữ liệu và điều kiện trước UAT

### 5.1. Môi trường

- Dùng môi trường UAT/sandbox có cấu hình gần với production.
- Xác nhận version, company/legal entity, warehouse và timezone.
- Tích hợp WMS/vận tải/ngân hàng dùng endpoint giả lập.
- Không gửi lệnh thanh toán hoặc giao dịch thật.
- Có snapshot để reset từng nhánh độc lập.
- Log, audit trail và timestamp phải bật.

### 5.2. Master data

Kiểm tra trước:

- TM01 và K01 tồn tại, đúng phạm vi.
- HH-08 có UoM chiếc, lot L8 và quy tắc quản lý lô phù hợp.
- KH-08 có điều khoản bán chịu và hạn mức đúng theo ca chính.
- NCC-08 có hồ sơ đã xác minh; NCC-88 là hồ sơ trùng định danh cần giữ xác minh.
- VC-01 và VC-02 có vai trò nhà vận tải/nhà cung cấp dịch vụ theo dữ liệu test.
- A01, A02 và các handling unit HU-81, HU-82, HU-RT08 có thể truy vết.

### 5.3. Dữ liệu giao dịch đầu vào

| Chứng từ | Dữ kiện |
|---|---|
| PR-08 | Duyệt ngày 01/06 cho 100 chiếc |
| PO-08 | Ngày 02/06, 100 chiếc, tổng 10.000.000 |
| GR-81 / IV-81 | Ngày 04/06, nhận 60 chiếc lô L8 vào HU-81, A01; hóa đơn 6.000.000, chưa thanh toán |
| HOLD-08 | Ngày 05/06, khóa mua mới do đề nghị đổi tài khoản; PO cũ còn 40 chiếc |
| GR-82 / IV-82 | Ngày 07/06, sau phê duyệt tiếp tục PO cũ, nhận 40 chiếc cùng lô vào HU-82, A02; hóa đơn 4.000.000 |

Kết quả đầu vào: có 100 chiếc HH-08 để phục vụ UAT, tổng giá mua 10.000.000. Tỷ lệ giao đúng hạn theo số chiếc là 60%; đợt hai trễ một ngày so với hạn 06/06.

### 5.4. Kiểm soát hồ sơ nhà cung cấp

NCC-08 có mã đăng ký mẫu DK08 và tài khoản thử TK08, quyền bán HH-08 cho M01 đến 30/06. NCC-88 có cùng DK08 nhưng khai tài khoản khác, phải chuyển xác minh trước khi cấp mã. Tách người yêu cầu, người xác minh và trưởng mua phê duyệt.

Trong ca chính, khóa mua mới không tự động hủy PO-08. Trưởng mua duyệt tiếp nhận nốt 40 chiếc còn lại, không mở quyền đặt đơn mới. Kế toán khóa thanh toán độc lập đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký vào 16/06. Hồ sơ đổi ngân hàng bị bác; tiếp tục dùng tài khoản cũ đã xác minh. Người đề nghị không được tự gỡ khóa.

Đây là điều kiện nguồn hàng của ca UAT. Test tạo thêm 10 chiếc mua mới là nhánh độc lập và phải bị chặn; không cộng 10 chiếc đó vào 100 chiếc của ca chính.

## 6. Ca chính O2C: SO-08 đến RC-08

### 6.1. Tạo đơn bán SO-08

Ngày **09/06/2026**, Sales Key User tạo đơn bán chịu **SO-08**:

| Trường | Giá trị |
|---|---:|
| Customer | KH-08 |
| Item | HH-08 |
| Quantity | 75 chiếc |
| Unit price | 160.000 |
| Order value | 12.000.000 |
| Available credit trước khi bán | 13.000.000 |
| Headroom sau khi ghi nhận exposure đơn | 1.000.000 |

Expected result:

- Đơn được lưu đúng customer, item, đơn vị, số lượng và giá.
- Tổng đơn là 75 × 160.000 = 12.000.000.
- Exposure 12.000.000 không vượt phần hạn mức còn lại 13.000.000.
- Đơn không bị credit hold; có thể chuyển sang kiểm tra tồn và giữ hàng.
- Lưu sales order ID, pricing detail, credit check result và timestamp.

### 6.2. Kiểm tra tồn và reservation

Tại thời điểm xử lý SO-08, kho có:

- A01 / HU-81 / lô L8: 60 chiếc.
- A02 / HU-82 / lô L8: 40 chiếc.
- Tổng khả dụng trước reservation: 100 chiếc.

Hệ thống giữ 75 chiếc cho SO-08. Expected result:

- Reservation đúng 75 chiếc, không vượt tồn.
- Sau reservation, khả dụng còn 25 chiếc.
- Không giữ trùng khi người dùng gửi lại cùng yêu cầu.
- Reservation liên kết được với SO-08 và các kho/kiện được phân bổ.

### 6.3. Pick và giao lần thứ nhất DL-81

Ngày **10/06/2026**, kho lấy 50 chiếc từ A01/HU-81:

- DL-81: 50 chiếc lô L8.
- FO-81: chuyến vận tải giao cho KH-08.
- Khách hẹn nhận 10/06 lúc 10:00; thực tế nhận 09:50.

Expected result:

- Chỉ trừ 50 chiếc khỏi HU-81 khi bước xuất kho được post.
- Ghi nhận actual shipment và POD/giờ nhận 09:50.
- Đơn còn 25 chiếc chưa giao.
- FO-81 có tải thực giao 50 kg vì mỗi chiếc nặng 1 kg.
- Giao sớm 10 phút so với giờ hẹn đã duyệt.

### 6.4. Pick và giao lần thứ hai DL-82

Ngày **11/06/2026**, kho lấy 25 chiếc từ A02/HU-82:

- DL-82: 25 chiếc lô L8.
- FO-82: chuyến giao thứ hai.
- Hẹn ban đầu: 10/06 lúc 11:00.
- Khách duyệt dời lịch vào 09:00 ngày 10/06, sang 11/06 lúc 11:00.
- Khách nhận thực tế: 11/06 lúc 11:20.

Expected result:

- Chỉ trừ 25 chiếc khỏi HU-82 một lần.
- SO-08 được giao đủ 75 chiếc qua hai delivery: DL-81 50 và DL-82 25.
- FO-82 trễ 20 phút so với lịch mới đã được khách duyệt.
- Nếu so lịch gốc, FO-82 trễ 24 giờ 20 phút; báo cáo UAT phải dùng lịch đã duyệt gần nhất để đo KPI đúng.
- Máy quét gửi lại cùng tác vụ lấy 25 chiếc không được trừ tồn thêm lần nữa.

### 6.5. Nhận phiếu xuất và lập hóa đơn AR-08

Phiếu xuất DL-82 của kho thuê ngoài tới ERP ngày **12/06 lúc 07:30**, tức 23 giờ sau giờ xuất thực tế 11/06 lúc 08:30. Đây là độ trễ ghi nhận chứng từ tại ERP; không dùng timestamp này để đo giờ khách nhận hàng.

ERP đã nhận cả DL-81 và DL-82 trước khi AR lập hóa đơn. Ngày **12/06 lúc 08:00**, AR Accountant lập một hóa đơn **AR-08** cho toàn bộ 75 chiếc:

75 × 160.000 = **12.000.000**.

Expected result:

- AR-08 tham chiếu cả DL-81 và DL-82.
- Số lượng invoice là 75 chiếc, không phải 50 hoặc 25 riêng lẻ.
- Giá trị invoice là 12.000.000.
- Không invoice trước khi phiếu xuất đủ điều kiện được ghi nhận theo policy.
- Không tạo hóa đơn thứ hai khi người dùng gửi lại lệnh lập invoice.
- Customer balance tăng đúng 12.000.000 trước khi ghi nhận return/receipt.

### 6.6. Trả hàng RT-08 và credit note CM-08

Ngày **12/06 lúc 10:00**, sau khi AR-08 được lập, khách trả **5 chiếc** lô L8 từ DL-82:

- Return ID: RT-08.
- Hàng trả vào kiện mới HU-RT08 tại A02.
- Hàng đủ điều kiện bán lại.
- Credit note CM-08 giảm phải thu 5 × 160.000 = **800.000**.

Expected result:

- RT-08 tham chiếu đúng DL-82 và AR-08.
- Nhập lại đúng 5 chiếc vào HU-RT08, A02, lô L8.
- CM-08 giảm AR-08 đúng 800.000.
- Số dư AR sau credit note là 11.200.000.
- Gửi lại RT-08 giữ nguyên mã không tạo thêm kiện, phiếu nhập hoặc credit note.
- Lịch sử giao 25 chiếc ban đầu vẫn còn; return được thể hiện bằng chứng từ riêng.

### 6.7. Thu tiền RC-08

Ngày **20/06**, nhận **8.000.000** từ KH-08, tham chiếu AR-08:

- Receipt ID: RC-08.
- Amount: 8.000.000.
- Applied document: AR-08.

Expected result:

- Receipt được ghi nhận một lần.
- 8.000.000 được áp dụng vào công nợ KH-08 theo đúng chứng từ.
- Không áp dụng vượt số dư phải thu.
- Số dư AR còn lại: 11.200.000 − 8.000.000 = **3.200.000**.
- RC-08 có bank/cash reference, ngày nhận, người nhập và người duyệt theo policy.

## 7. Đối soát số lượng, giá vốn và công nợ của ca chính

### 7.1. Tồn theo kiện sau giao và trả hàng

| Vị trí/kiện | Tồn đầu nhận | Giao | Trả lại | Tồn cuối |
|---|---:|---:|---:|---:|
| A01 / HU-81 | 60 | 50 | 0 | 10 |
| A02 / HU-82 | 40 | 25 | 0 | 15 |
| A02 / HU-RT08 | 0 | 0 | 5 | 5 |
| **Tổng** | **100** | **75** | **5** | **30** |

Kiểm tra tổng: 100 − 75 + 5 = **30 chiếc**. Tồn phải truy được theo item HH-08, lot L8, warehouse/location và handling unit. Kiện hàng trả phải được nhận diện riêng, không nhập lẫn vào HU-82.

### 7.2. Phân bổ cước mua và giá vốn

Ngày 15/06, hóa đơn cước mua IN-08 của VC-01 là 1.000.000. Phân bổ cho toàn bộ 100 chiếc:

- Cước mua trên mỗi chiếc: 1.000.000 / 100 = 10.000.
- Giá mua ban đầu mỗi chiếc: 100.000.
- Giá vốn sau phân bổ cước mua: 110.000/chiếc.
- Tổng giá trị lô: 100 × 110.000 = 11.000.000.

Phân bổ phải tính cả hàng đã bán, không dồn toàn bộ 1.000.000 vào 30 chiếc còn lại.

### 7.3. Giá vốn và tồn cuối

- Số lượng bán thuần: 75 − 5 = 70 chiếc.
- Giá vốn thuần: 70 × 110.000 = **7.700.000**.
- Tồn cuối: 30 × 110.000 = **3.300.000**.
- Tổng kiểm tra: 7.700.000 + 3.300.000 = 11.000.000.

### 7.4. Doanh thu và công nợ

| Chỉ tiêu | Số tiền |
|---|---:|
| AR-08 trước trả hàng | 12.000.000 |
| CM-08 | (800.000) |
| Doanh thu thuần | **11.200.000** |
| RC-08 | (8.000.000) |
| AR còn phải thu | **3.200.000** |

Kiểm tra aging/customer balance phải đúng KH-08 và đúng invoice. Không chỉ kiểm tra tổng AR của toàn công ty.

### 7.5. Lãi gộp và cước giao hàng

- Doanh thu thuần: 11.200.000.
- Giá vốn thuần: 7.700.000.
- Lãi gộp: **3.500.000**.
- Chi phí vận tải bán hàng được chấp nhận: 1.100.000.
- Phần còn lại sau cước bán: **2.400.000**.

Cước giao cho khách là chi phí bán hàng riêng, không cộng vào giá nhập HH-08. Không nhầm cước mua IN-08 với cước bán FO-81/FO-82.

## 8. UAT test matrix cho ca chính

| Test ID | Điểm kiểm tra | Expected result |
|---|---|---|
| UAT-O2C-01 | Kiểm tra nguồn hàng | 100 chiếc HH-08, lô L8, đúng kiện và vị trí |
| UAT-O2C-02 | Tạo SO-08 | 75 × 160.000 = 12.000.000 |
| UAT-O2C-03 | Credit check ca chính | Available credit 13.000.000; đơn 12.000.000 được qua |
| UAT-O2C-04 | Reservation | Giữ 75, khả dụng còn 25 |
| UAT-O2C-05 | DL-81 | Giao 50 từ A01/HU-81 |
| UAT-O2C-06 | DL-82 | Giao 25 từ A02/HU-82 |
| UAT-O2C-07 | Rescan DL-82 | Không trừ thêm 25 chiếc |
| UAT-O2C-08 | Ghi nhận giờ giao | FO-81 sớm 10 phút; FO-82 trễ 20 phút so lịch mới |
| UAT-O2C-09 | Nhận phiếu xuất DL-82 | ERP nhận 12/06 07:30; tách khỏi KPI giờ giao |
| UAT-O2C-10 | Lập AR-08 | Một invoice 12.000.000 tham chiếu hai delivery |
| UAT-O2C-11 | RT-08/CM-08 | Trả 5 chiếc, giảm AR 800.000 |
| UAT-O2C-12 | Gửi lại RT-08 | Không tạo return/credit note thứ hai |
| UAT-O2C-13 | RC-08 | Thu 8.000.000, AR còn 3.200.000 |
| UAT-O2C-14 | Inventory reconciliation | Tồn 30 chiếc theo 3 handling units |
| UAT-O2C-15 | Valuation | Unit cost 110.000; tồn 3.300.000; COGS 7.700.000 |
| UAT-O2C-16 | Sales freight | Chấp nhận 1.100.000; không nhận duplicate surcharge |
| UAT-O2C-17 | Financial reconciliation | Doanh thu thuần 11.200.000; phần còn lại sau cước bán 2.400.000 |

Mỗi test phải có actual result, evidence ID, tester, reviewer và Test Run ID. Nếu một test fail, ghi defect riêng và không sửa actual result thành Pass khi chưa retest.

## 9. Nhánh ngoại lệ độc lập: chặn tín dụng và release REL-08

Đây là test run riêng. Reset dữ liệu trước khi chạy; không thay đổi SO-08 hoặc AR-08 của ca chính.

### 9.1. Dữ liệu test

- Credit limit KH-08: 13.000.000.
- Dư nợ cũ: 2.000.000.
- Chưa có đơn hàng khác đang giữ hạn mức.
- Đơn SO-CR08: 12.000.000.

Exposure dự kiến = 2.000.000 + 12.000.000 = 14.000.000, vượt hạn mức 1.000.000.

### 9.2. Bước thực hiện

1. Sales Key User tạo SO-CR08 trị giá 12.000.000.
2. Hệ thống tính dư nợ cũ cộng đơn mới.
3. Kiểm tra trạng thái credit hold và chặn giao hàng.
4. Ghi lý do vượt hạn mức 1.000.000.
5. Đối chiếu khoản thu nợ cũ 1.500.000.
6. Credit Controller tính lại exposure: dư nợ còn 500.000 + đơn 12.000.000 = 12.500.000.
7. Trưởng tín dụng kiểm tra và phê duyệt release REL-08.
8. Hệ thống release theo đúng approval; không cho nhân viên bán hàng tự gỡ hold.
9. Khi lập hóa đơn, thay phần giữ hạn mức trên đơn bằng công nợ tương ứng, không tính cả reservation và AR hai lần.

### 9.3. Expected result

- Trước khi thu nợ và release: đơn bị chặn, không được giao.
- Sau khi thu 1.500.000: exposure 12.500.000, còn headroom 500.000.
- Chỉ người có thẩm quyền mới được phê duyệt REL-08.
- Audit log lưu người duyệt, thời gian, lý do và số tiền.
- Không phát sinh double counting giữa credit reservation và AR.

## 10. Nhánh ngoại lệ độc lập: hai đơn cùng tranh chiếc cuối

Đây là test concurrency riêng, dùng snapshot mới và reset sau mỗi lượt.

### 10.1. Dữ liệu

- K01 chỉ còn **1 chiếc HH-08 khả dụng**.
- Không có reservation đang mở.
- POS-08 và WEB-08 cùng yêu cầu 1 chiếc lúc **09:00**.
- Không cho phép tồn âm.

### 10.2. Lượt A: POS-08 giữ trước

1. Gửi đồng thời yêu cầu giữ 1 chiếc từ POS-08 và WEB-08.
2. Ghi nhận transaction/sequence order thực tế.
3. Giả định POS-08 được hệ thống chốt giữ trước.
4. Kiểm tra WEB-08 ở trạng thái chờ bổ sung, không được giao hoặc thu tiền.
5. Gửi lại yêu cầu giữ của POS-08 cùng mã.
6. Xuất POS-08 đúng một lần.

Expected result:

- Sau giữ chỗ: tồn vật lý 1, đã giữ 1, khả dụng 0.
- Retry POS-08 không tạo reservation thứ hai.
- WEB-08 vẫn chờ, không tạo tồn âm.
- Sau khi xuất POS-08: tồn vật lý 0.

### 10.3. Lượt B: WEB-08 giữ trước

Reset về baseline một chiếc, chạy lại từ đầu và đảo thứ tự xử lý để WEB-08 thắng. Expected result đổi bên: WEB-08 được giữ và POS-08 chờ; không được giữ cả hai.

### 10.4. Hủy đơn thắng trước khi xuất

Trong một run riêng, hủy đơn thắng trước khi xuất. Hệ thống phải giải phóng đúng 1 chiếc rồi mới cho đơn đang chờ được giữ. Lưu event release, người thực hiện và trạng thái của đơn chờ.

## 11. Nhánh ngoại lệ độc lập: kiểm kê, pick thiếu và giảm số lượng

### 11.1. Kiểm kê khi tác vụ pick còn mở

Tạo snapshot riêng. Nếu tác vụ lấy hàng vẫn mở, ghi thời điểm chốt kiểm kê, trạng thái task, số lượng đã lấy và số lượng còn mở. Đối chiếu vật lý và hệ thống trước khi duyệt variance. Không chốt kiểm kê trong khi task đang thay đổi số lượng mà không ghi nhận cut-off.

### 11.2. Tách trạng thái chất lượng trong HU-82

Từ 40 chiếc vật lý trong HU-82:

- 35 chiếc đạt điều kiện xuất.
- 5 chiếc chờ kiểm tra chất lượng.

Expected result: tổng vật lý vẫn 40; khả dụng để pick là 35; 5 chiếc chờ kiểm không được xuất. Trạng thái quality phải hiển thị riêng và có lịch sử chuyển trạng thái.

### 11.3. Chỉ lấy được 23 trên yêu cầu 25

Trong một run riêng, tạo yêu cầu pick 25 chiếc nhưng kho chỉ xác nhận lấy được 23:

- Ghi nhận 23 chiếc đã pick.
- Giữ 2 chiếc ở trạng thái open/backorder.
- Không tạo delivery cho 25 chiếc nếu thực tế chỉ có 23 được xuất.
- Không tự đóng dòng còn thiếu.
- Cập nhật ETA và thông báo cho người phụ trách đơn.

### 11.4. Khách giảm số lượng sau khi đã pick

Trong một run mới, pick đủ 25 chiếc nhưng khách giảm yêu cầu còn 20 trước khi xuất:

- Không xuất 25 chiếc theo yêu cầu cũ.
- Hủy/điều chỉnh phần giữ chỗ đúng 5 chiếc.
- Trả 5 chiếc về A02 theo quy trình kho.
- Chỉ giao 20 chiếc sau khi thay đổi được duyệt.
- Kiểm tra reservation, picking task và delivery quantity cùng khớp 20.

Mỗi nhánh phải có Run ID riêng; không sửa số liệu của DL-82 trong ca chính.

## 12. Nhánh ngoại lệ độc lập: tải xe và lịch giao

### 12.1. Hai đơn độc lập vượt tải xe

Hai đơn độc lập cùng tuyến có tải lần lượt **30 kg** và **25 kg**. Một xe chỉ chở tối đa **50 kg**:

- Tổng tải yêu cầu: 55 kg.
- Vượt tải: 5 kg.
- Không được gom cả hai đơn lên xe 50 kg.

Nếu nhà vận tải từ chối chuyến thứ hai, giữ 25 kg ở trạng thái chờ phân công xe, cập nhật ETA và thông báo cho người phụ trách. Không đánh dấu đã giao hoặc tạo POD khi chưa giao thực tế.

### 12.2. Kiểm tra KPI giao hàng theo lịch đã duyệt

| Chuyến | Xuất kho | Hẹn đầu | Hẹn đã duyệt | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Expected result:

- FO-81 sớm 10 phút.
- FO-82 trễ 20 phút so với lịch đã duyệt gần nhất.
- FO-82 trễ 24 giờ 20 phút so với lịch ban đầu; báo cáo phải thể hiện rõ nếu dùng mốc gốc.
- Khách đã duyệt dời lịch FO-82 lúc 09:00 ngày 10/06.
- Phiếu xuất DL-82 về ERP sau 23 giờ; chỉ số này đo độ trễ ghi nhận chứng từ, không phải thời gian giao hàng.

### 12.3. Kiểm tra cước vận tải bán hàng

Mỗi chuyến có công thức cước:

200.000 + 8.000 × kg thực giao + phụ phí 50.000/chuyến.

| Chuyến | Tải | Tiền trước phụ phí | Phụ phí | Tổng |
|---|---:|---:|---:|---:|
| FO-81 | 50 kg | 600.000 | 50.000 | 650.000 |
| FO-82 | 25 kg | 400.000 | 50.000 | 450.000 |
| **Tổng** | **75 kg** | **1.000.000** | **100.000** | **1.100.000** |

VC-02 đòi 1.150.000 vì lặp một phụ phí. Expected result:

- Chỉ chấp nhận 1.100.000 sau điều chỉnh.
- Từ chối 50.000 phụ phí bị lặp.
- Hạch toán 1.100.000 riêng vào chi phí bán hàng.
- Chưa chi tại thời điểm chốt ca; phải trả VC-02 còn 1.100.000.
- Không cộng cước bán vào giá nhập HH-08.

## 13. Nhánh đầu vào độc lập: kiểm soát hóa đơn mua và nguồn hàng

Nhánh này kiểm tra tính đúng của hàng đầu vào phục vụ O2C. Chạy trong Test Run riêng và giữ liên kết với PO/GR, không cộng thêm số lượng ngoài ca chính.

### 13.1. Khóa mua mới và tiếp tục PO cũ

1. Tạo đề nghị mua mới 10 chiếc từ NCC-08 khi HOLD-08 đang hiệu lực.
2. Xác nhận hệ thống chặn đơn mới.
3. Kiểm tra PO-08 còn 40 chiếc đã được duyệt trước đó.
4. Trưởng mua phê duyệt tiếp tục nhận 40 chiếc của PO-08.
5. Xác nhận không mở quyền đặt đơn mới và không tạo PO thay thế.
6. Kiểm tra payment hold độc lập đến khi xác minh bank details vào 16/06.
7. Xác nhận hồ sơ đổi ngân hàng bị bác và tài khoản cũ đã xác minh tiếp tục được dùng.
8. Sau khi hoàn tất PO-08, đối chiếu công nợ trước khi ngừng sử dụng hồ sơ nhà cung cấp; giữ nguyên lịch sử và liên kết chứng từ.

### 13.2. Kiểm tra dung sai hóa đơn IV-81

Trong một nhánh riêng, dung sai số lượng bằng 0 và đơn giá đúng 100.000 đồng:

- GR-81 thực nhận: 60 chiếc.
- Bản nháp hóa đơn: 61 chiếc.
- Chênh lệch: 1 chiếc = 100.000 đồng.

Expected result:

- Giữ bản nháp 61 chiếc ở trạng thái chờ xử lý sai lệch.
- Chỉ ghi nhận bản đúng 60 chiếc, trị giá 6.000.000.
- Chặn bản trùng có cùng nhà cung cấp, số hóa đơn và giá trị.
- Không sửa receipt hoặc tồn kho để làm khớp hóa đơn sai.

## 14. Test case tổng hợp và bằng chứng bắt buộc

### 14.1. Evidence cho từng bước O2C

- Sales order: SO-08, pricing detail, credit check và reservation.
- Warehouse: pick task, HU/lot/location, DL-81, DL-82 và scan event.
- Delivery: FO-81/FO-82, giờ hẹn đã duyệt, POD và actual receipt time.
- Billing: AR-08, tham chiếu delivery, quantity/price/value.
- Return: RT-08, HU-RT08, trạng thái kiểm tra hàng và CM-08.
- Cash: RC-08, receipt allocation, bank/cash reference và customer balance.
- Reconciliation: stock by HU, AR by invoice/customer, valuation, COGS và sales freight.

### 14.2. Metadata của evidence

Mỗi evidence cần:

- Test Case ID và Test Run ID.
- Environment, company, warehouse và version.
- Timestamp/timezone.
- User/role thực hiện.
- Document ID, message ID, job ID hoặc transaction ID.
- Expected result và actual result.
- Người review và kết luận.

### 14.3. Evidence không đủ

Ảnh chụp trạng thái “Success” không đủ nếu không có document ID và số lượng/giá trị. Một báo cáo tổng không đủ nếu rủi ro là sai theo từng customer hoặc từng handling unit. Phải lấy bằng chứng ở đúng cấp dữ liệu mà yêu cầu nghiệp vụ cần xác nhận.

### 14.4. Mã test cho các nhánh độc lập

| Test ID | Nhánh | Kết quả chính cần chứng minh |
|---|---|---|
| UAT-EXC-01 | SO-CR08 / REL-08 | Chặn vượt hạn mức; release sau thu nợ và phê duyệt |
| UAT-EXC-02 | POS-08 / WEB-08 | Chỉ một đơn giữ chiếc cuối; retry không giữ trùng |
| UAT-EXC-03 | HU-82 quality split | 35 đạt, 5 chờ kiểm; tổng vật lý 40 |
| UAT-EXC-04 | Partial pick | Pick 23/25; giữ 2 chiếc open/backorder |
| UAT-EXC-05 | Customer quantity reduction | Pick 25, khách giảm 20; trả 5 về A02 trước xuất |
| UAT-EXC-06 | Truck capacity | 55 kg không được xếp lên xe tải tối đa 50 kg |
| UAT-EXC-07 | Delivery KPI | Tính theo lịch đã duyệt; tách độ trễ chứng từ ERP |
| UAT-EXC-08 | HOLD-08 / PO-08 / IV-81 | Chặn mua mới, tiếp tục PO cũ có duyệt, giữ invoice sai 61 chiếc |
| UAT-FIN-01 | PAY-08 | P1 không retry sau khi bank đã ghi nợ; P2R tham chiếu lệnh bị từ chối |

Mỗi mã trên là một test case riêng. Tạo Test Run ID mới cho từng lượt và ghi rõ snapshot/reset point.

## 15. Trình tự thực hiện UAT và quản lý test run

### 15.1. Trình tự ca chính

1. Kiểm tra môi trường, master data, tồn đầu và trạng thái PO/GR.
2. Xác nhận 100 chiếc HH-08 đã nhận, đúng lô và đúng kiện.
3. Tạo SO-08, kiểm tra giá và hạn mức tín dụng.
4. Reservation 75 chiếc và kiểm tra tồn khả dụng.
5. Thực hiện DL-81 và DL-82, ghi nhận pick/ship/POD.
6. Kiểm tra rescan DL-82 không làm giảm tồn lần hai.
7. Nhận đủ phiếu xuất vào ERP, lập AR-08.
8. Thực hiện RT-08/CM-08, kiểm tra retry cùng mã.
9. Ghi RC-08 và đối chiếu AR còn lại.
10. Chạy reconciliation tồn, giá vốn, doanh thu, chi phí vận tải và công nợ.

### 15.2. Trình tự các nhánh độc lập

Chạy mỗi nhánh trên snapshot riêng:

- Credit hold SO-CR08 và release REL-08.
- POS-08/WEB-08 tranh một chiếc cuối.
- HU-82 split quality, pick thiếu 23/25 và khách giảm từ 25 còn 20.
- Hai đơn 30 kg và 25 kg vượt tải xe 50 kg.
- HOLD-08, PO cũ và kiểm tra dung sai IV-81.

Mỗi nhánh có Run ID, baseline, actual result và reset confirmation riêng. Không lấy kết quả của một nhánh làm opening balance hoặc transaction trong nhánh khác.

### 15.3. Điều kiện trước mỗi run

- Snapshot đúng version và dữ liệu đã xác nhận.
- User/role và quyền phê duyệt đúng.
- Không còn task, reservation, queue hoặc message từ run trước.
- Document ID và external reference chưa được dùng trong snapshot hiện tại.
- Log/audit trail bật.
- Tester biết điểm dừng và cách reset.

### 15.4. Khi test fail

Tester ghi actual result, evidence và defect ID. Không sửa trực tiếp dữ liệu test để biến kết quả thành Pass. Defect phải có severity, owner, root cause nếu biết, target fix version, retest case và regression scope.

## 16. Kiểm thử tài chính liên quy trình: PAY-08

PAY-08 là test Treasury/AP riêng, không phải bước thu tiền O2C và không làm thay đổi AR-08/RC-08. Chạy với Test Run ID khác. Chỉ dùng tệp giả lập ở môi trường thử, không đưa thông tin tài khoản thật vào dữ liệu.

### 16.1. Dữ liệu lô thanh toán

Ngày 18/06:

- NV-LAP lập lô PAY-08 gồm P1 trả NCC-08 cho IV-81 và IV-82, tổng 10.000.000.
- P2 trả VC-01 cho IN-08, số tiền 1.000.000.
- NV-DUYET kiểm tra tổng 11.000.000 và phê duyệt trước khi gửi.
- Mẫu dòng gồm mã lô, mã lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc.

### 16.2. Diễn tiến và expected result

| Giờ | Sự kiện mô phỏng | Expected result |
|---|---|---|
| 09:00 | ACK-08 xác nhận đã nhận tệp | P1 và P2 còn chờ kết quả thanh toán |
| 09:03 | Mất phản hồi P1; P2 bị trả vì sai mã thụ hưởng | Tra cứu P1 theo mã gốc; không gửi lại cả lô; IN-08 còn mở |
| 09:10 | Sao kê BK-81 ghi nợ 10.000.000 cho P1 | Đối chiếu đúng IV-81 và IV-82; chỉ một lần ghi nợ |
| 10:00 | Sửa mã VC-01, duyệt lô PAY-08R chỉ có P2R tham chiếu P2 | Giữ lịch sử từ chối P2; không lập thêm hóa đơn |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; gửi lại cùng thông báo | Sao kê có hai dòng thanh toán duy nhất, tổng chi 11.000.000 |

Không retry P1 chỉ vì mất phản hồi: sao kê đã chứng minh P1 được ghi nợ. P2 bị từ chối phải được sửa người thụ hưởng, duyệt và gửi lại bằng lệnh mới có tham chiếu P2; không tạo hóa đơn mới. Gửi lại cùng thông báo BK-82 không được tạo thêm dòng ghi nợ hoặc cập nhật thanh toán lần hai.

## 17. Đối soát toàn bộ sổ giản lược TM-08

Phần này là kiểm tra liên quy trình sau khi O2C và PAY-08 đã chạy trong các Test Run riêng, không cộng các sự kiện AP vào kết quả UAT O2C.

### 17.1. Dòng tiền

- Tiền đầu kỳ: 20.000.000.
- Thu khách RC-08: +8.000.000.
- Chi NCC-08 qua P1: −10.000.000.
- Chi VC-01 qua P2R: −1.000.000.
- Dòng tiền thuần: −3.000.000.
- Tiền cuối kỳ: **17.000.000**.

### 17.2. Công nợ và tài sản cuối kỳ

- Phải thu KH-08: 3.200.000.
- Phải trả NCC-08: 0.
- Phải trả VC-01: 0.
- Phải trả VC-02: 1.100.000.
- Tồn kho HH-08: 3.300.000.
- Kết quả kỳ sau cước bán: 2.400.000.

### 17.3. Kiểm tra cân đối giản lược

Tài sản:

17.000.000 tiền + 3.200.000 phải thu + 3.300.000 tồn kho = **23.500.000**.

Nguồn vốn và nghĩa vụ:

1.100.000 phải trả VC-02 + 20.000.000 vốn đầu kỳ + 2.400.000 kết quả kỳ = **23.500.000**.

Hai bên bằng nhau. Đây là phép kiểm tra tổng hợp; UAT vẫn phải kiểm tra chi tiết AR theo KH-08, tồn theo từng HU và AP theo từng nhà cung cấp. Không dùng cân đối tổng để che sai partner, lot hoặc chứng từ.

## 18. Tiêu chí pass/fail và nghiệm thu UAT

### 18.1. Điều kiện Pass cho ca O2C

- SO-08 đúng 75 chiếc, đơn giá 160.000, tổng 12.000.000.
- Credit check ca chính được thông qua với available credit 13.000.000.
- DL-81 50 chiếc và DL-82 25 chiếc, không duplicate.
- AR-08 đúng 75 chiếc, 12.000.000, tham chiếu hai delivery.
- RT-08 nhận 5 chiếc vào HU-RT08; CM-08 giảm 800.000 đúng một lần.
- RC-08 thu 8.000.000 đúng một lần; AR còn 3.200.000.
- Tồn cuối 30 chiếc: HU-81 10, HU-82 15, HU-RT08 5.
- Giá vốn 110.000/chiếc; COGS 7.700.000; tồn cuối 3.300.000.
- Chi phí giao hàng bán được chấp nhận 1.100.000; khoản trùng 50.000 bị từ chối.
- Bằng chứng và audit trail đầy đủ.

### 18.2. Điều kiện Pass cho nhánh ngoại lệ

- Credit hold chặn SO-CR08 cho đến khi thu nợ và REL-08 được duyệt.
- Chỉ một trong POS-08/WEB-08 giữ chiếc cuối; không âm kho.
- Pick thiếu giữ lại phần chưa lấy; giảm số lượng sau pick trả phần dư về kho.
- Không ghép 55 kg lên xe có tải tối đa 50 kg.
- Đơn mua mới bị chặn khi HOLD-08 có hiệu lực; PO-08 cũ tiếp tục theo phê duyệt.
- IV-81 sai 61 chiếc bị giữ; chỉ ghi nhận 60 chiếc đúng.

### 18.3. Điều kiện No-go

Không ký UAT Pass nếu:

- Sai khách hàng, mặt hàng, số lượng, đơn giá hoặc số dư.
- Có duplicate receipt, shipment, invoice, return, credit note hoặc cash receipt.
- Giao hàng vượt credit hold hoặc vượt tồn khả dụng.
- Tồn kho âm hoặc không truy được theo lô/kiện.
- Không đối chiếu được AR theo customer/invoice.
- Không chứng minh được retry an toàn hoặc trạng thái commit.
- Có lỗi nghiêm trọng về SoD, quyền hoặc audit trail.

### 18.4. Defect severity

- Critical: sai số dư trọng yếu, duplicate tiền/giao dịch, giao vượt hạn mức, mất dữ liệu hoặc lỗi kiểm soát bắt buộc.
- High: quy trình O2C cốt lõi bị chặn hoặc sai ở nhiều khách hàng/kho.
- Medium: một chức năng phụ bị hạn chế nhưng có workaround được duyệt.
- Low: hiển thị/tài liệu không ảnh hưởng kết quả nghiệp vụ.

Severity phải theo tác động thực tế và policy. Không hạ severity chỉ để ký nghiệm thu.

### 18.5. Retest và regression

Sau khi sửa:

1. Retest đúng case đã fail.
2. Chạy regression các luồng phụ thuộc: reservation, delivery, invoice, return, receipt và reconciliation.
3. Xác minh dữ liệu trước/sau và không có duplicate.
4. Reviewer xác nhận evidence.
5. Cập nhật defect status và version đã kiểm thử.

## 19. Bài tập tự thực hành

**Tình huống:** Bạn là UAT Lead cho TM01. Hãy lập test pack O2C cho SO-08 theo dữ liệu TM-08 ở các phần trên. Trong lượt chạy đầu, hệ thống có các dấu hiệu:

- Máy quét gửi lại tác vụ lấy 25 chiếc của DL-82.
- Phiếu xuất DL-82 đến ERP sau giờ xuất thực tế 23 giờ.
- RT-08 được gửi lại cùng mã sau khi CM-08 đã tạo.
- Khách đã trả 8.000.000 vào ngày 20/06.
- Nhà vận tải yêu cầu 1.150.000 dù hai chuyến có tổng cước được chấp nhận 1.100.000.

**Yêu cầu:**

1. Viết test case từ SO-08 đến RC-08 với precondition, steps, expected result và evidence.
2. Tính giá trị SO-08, CM-08, AR còn lại, tồn cuối, COGS và lãi sau cước bán.
3. Xác định tác động của rescan DL-82 và retry RT-08.
4. Tách thời gian giao hàng của khách khỏi thời gian phiếu xuất được ghi nhận ở ERP.
5. Nêu cách xử lý khoản cước VC-02 bị lặp phụ phí.
6. Thiết kế test run riêng cho SO-CR08 và POS-08/WEB-08.
7. Đề xuất điều kiện ký UAT và các trường hợp No-go.

### 19.1. Gợi ý tự đối chiếu

- SO-08 = 75 × 160.000 = 12.000.000.
- CM-08 = 5 × 160.000 = 800.000.
- AR còn lại = 12.000.000 − 800.000 − 8.000.000 = 3.200.000.
- Tồn cuối = 100 − 75 + 5 = 30 chiếc; phân bổ 10 ở HU-81, 15 ở HU-82, 5 ở HU-RT08.
- Giá vốn đơn vị = 100.000 + 1.000.000/100 = 110.000.
- COGS = 70 × 110.000 = 7.700.000; tồn cuối = 30 × 110.000 = 3.300.000.
- Lãi gộp = 11.200.000 − 7.700.000 = 3.500.000; sau cước bán 1.100.000 còn 2.400.000.
- Rescan DL-82 và retry RT-08 cùng mã phải idempotent.
- FO-82 trễ 20 phút theo lịch đã duyệt mới; phiếu xuất đến ERP sau 23 giờ là chỉ số ghi nhận chứng từ.
- Cước VC-02 chấp nhận 1.100.000, từ chối 50.000 bị lặp.
- SO-CR08 bị chặn ở exposure 14.000.000; sau thu 1.500.000, exposure 12.500.000 và chỉ release khi được duyệt.

## 20. Checklist nghiệm thu UAT O2C

### Chuẩn bị

- [ ] Môi trường, version, timezone và snapshot được xác nhận.
- [ ] Master data, role và dữ liệu đầu vào đúng TM-08.
- [ ] Có Test Plan, test case, expected result và evidence owner.
- [ ] Các nhánh độc lập có Test Run ID và reset point riêng.

### Thực thi O2C

- [ ] SO-08 và credit check đạt.
- [ ] Reservation và pick đúng số lượng/kho/kiện/lô.
- [ ] DL-81 và DL-82 được ghi nhận đúng một lần.
- [ ] Giờ giao dùng lịch đã duyệt; độ trễ ERP được đo riêng.
- [ ] AR-08 tham chiếu cả hai delivery.
- [ ] RT-08/CM-08 đúng 5 chiếc và 800.000, không duplicate.
- [ ] RC-08 thu 8.000.000 và AR còn 3.200.000.

### Đối soát và ngoại lệ

- [ ] Tồn 30 chiếc truy được theo HU/location/lot.
- [ ] Unit cost 110.000; COGS 7.700.000; tồn 3.300.000.
- [ ] Cước bán 1.100.000, phụ phí trùng 50.000 bị từ chối.
- [ ] Credit hold, last item, partial pick và tải xe được kiểm thử riêng.
- [ ] Không có giao dịch trùng, tồn âm hoặc vượt quyền.

### Sign-off

- [ ] Actual result và evidence đầy đủ cho từng test.
- [ ] Defect có severity, owner, fix version, retest và regression.
- [ ] Không còn defect Critical/High chưa được xử lý hoặc quyết định đúng thẩm quyền.
- [ ] Business Process Owner và Finance/Warehouse/AR owner ký phần trách nhiệm.
- [ ] UAT Lead tổng hợp Pass/Fail/Blocked và phạm vi chưa kiểm thử.

**Kết quả cần đạt** là người dùng chứng minh được toàn bộ chuỗi từ đơn hàng đến thu tiền, cùng các ngoại lệ quan trọng, bằng dữ liệu và bằng chứng truy vết được. Một tổng số đúng không đủ nếu khách hàng, chứng từ, kiện hàng hoặc trạng thái giao dịch bị sai. Chỉ ký nghiệm thu khi từng tiêu chí trọng yếu đạt, các nhánh độc lập không làm nhiễm dữ liệu ca chính và mọi ngoại lệ còn lại được ghi rõ owner, quyết định và thời hạn.
