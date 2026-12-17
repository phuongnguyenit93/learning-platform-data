# Tạo data access control từ nguồn cấp quyền đã chốt

> **Trọng tâm bài học:** Tạo DAC từ nguồn đã chốt là bảo toàn quyết định người dùng–miền dữ liệu, không phải chỉ chọn một bảng có đủ cột. **Nguyên tắc cốt lõi:** Chứng minh riêng nguồn quyền, mapping và tập đọc theo đúng ảnh/instant; count hoặc tổng tiền khớp không thay thế exact pairs, khóa chứng từ hay bằng chứng thực thi ở consumer.

## Mục tiêu học tập

- Thiết kế permissions projection đúng grain USER_ID–AUTH_SCOPE từ quyết định có phê duyệt, hiệu lực và thu hồi.
- Phân biệt Structure, Identifier Column, criterion và mapping criterion vào protected output.
- Tính tám cặp H1, bảy cặp H2 và expected riêng từng persona mà không trộn namespace hoặc currency.
- Kiểm chứng thiếu/thừa khóa, multiplicity, payload và scope ngay cả khi count hay tổng tiền không đổi.
- Phân biệt no-grant, tập dữ liệu hợp lệ rỗng, identity chưa xác minh và truy vấn lỗi để kết luận đúng phạm vi.
- Lập hồ sơ PASS/HOLD/UNKNOWN có owner, lịch sử quyền và điều kiện bổ sung runtime/consumer trước phát hành.

Một bảng quyền đã được duyệt chưa tự bảo vệ được báo cáo. Cần nối đúng người dùng, đúng dòng quyền còn hiệu lực, đúng tiêu chí của data access control và đúng cột ở đối tượng được bảo vệ. Chỉ một cột mapping nhầm sang tên công ty, hoặc một ảnh quyền cũ sau thu hồi, cũng có thể làm người dùng nhìn thấy sai tập chứng từ dù bảng tổng tiền vẫn hợp lý.

Bài thuộc chương **Quyền và tác vụ Datasphere** của module **SAP_DATA_ANALYTICS**. Phạm vi là đi từ một nguồn cấp quyền đã chốt đến thiết kế DAC có thể kiểm chứng: nguồn quyền, tiêu chí, mapping, tập dòng kỳ vọng và hồ sơ bàn giao. Điều cần giữ xuyên suốt là khả năng theo vết từ chứng từ SAP đến sản phẩm báo cáo mà không đổi phạm vi được phép xem trong quá trình mô hình hóa.

**Ranh giới thực hành:** Mọi mã người dùng, công ty, chứng từ, thời điểm và biên bản trong bài đều tổng hợp. JavaScript chỉ xử lý mảng trong bộ nhớ, không gọi SAP, không gửi request, không đọc tài khoản, không tạo quyền, không deploy và không ghi cơ sở dữ liệu. Các bước trên giao diện là bản thiết kế để người có thẩm quyền đối chiếu trong môi trường được giao, không phải chỉ thị thao tác trên tenant thật.

## 1. Chốt điều gì trước khi tạo DAC?

### 1.1 Ba loại bằng chứng không thay thế nhau

Có ba câu hỏi khác nhau cần trả lời:

1. **Nguồn quyền có đúng không?** Người có trách nhiệm đã duyệt người dùng nào được xem miền dữ liệu nào, tại mốc hiệu lực nào?
2. **Thiết kế có diễn đạt đúng không?** Permissions entity và DAC có giữ đúng danh tính, miền tiêu chí và phép mapping đã được duyệt?
3. **Đường tiêu thụ có thực thi đúng không?** Đúng phiên bản runtime, đúng danh tính consumer và đúng ảnh quyền đang tạo ra tập đọc nào?

Nếu oracle của bài trả đúng 3 dòng cho `alice.lab`, chỉ câu hỏi về mô hình tổng hợp được chứng minh. Không có bằng chứng nào trong đó xác nhận người thật đã đăng nhập đúng hoặc SAC đang dùng đúng phiên bản model. Ngược lại, một ảnh màn hình báo object đã deploy không chứng minh nguồn quyền đã được chủ dữ liệu duyệt.

Trong SAP Datasphere, permissions entity là bảng hoặc view cung cấp định danh và tiêu chí cho DAC. Bài chọn cấu trúc **Single Values**: quyền được biểu diễn bằng giá trị cụ thể, không dùng toán tử, khoảng hoặc phân cấp. Tài liệu SAP nêu người dùng không có định danh tương ứng trong permissions entity sẽ không thấy dòng trong protected view. Đây là lọc dòng, không phải bảo đảm đăng nhập thành công hay quyền mở mọi object. [SAP: Create a Single Values Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md)

### 1.2 Nguồn đã chốt phải có hợp đồng

Không gọi một file là “nguồn quyền chính thức” chỉ vì tên chứa `approved`. Hợp đồng của tình huống phải xác định tối thiểu các nội dung dưới đây.

| Thành phần hợp đồng lab | Giá trị trong bài | Nếu chưa có bằng chứng |
|---|---|---|
| Sản phẩm | Chi tiết chứng từ tháng 11, mọi ledger chỉ có `0L` trong fixture | Không tự mở rộng sang mọi kỳ hoặc ledger |
| Miền bảo vệ | Bộ ba `sourceSystem`, `client`, `company` | Giữ HOLD nếu company không duy nhất xuyên namespace |
| Danh tính | Mã chính xác do hợp đồng IdP lab quy định | Không dùng tên hiển thị, không tự thêm email |
| Ảnh quyền | `SYN_PERM_H1`, đọc lại được tại T0 | Không dùng ảnh gần giống hoặc bản nhớ cũ |
| Mốc hiệu lực | T0=`2026-12-17T02:00:00Z` | Không dùng giờ máy không rõ offset |
| Chủ phê duyệt | Vai trò tổng hợp `OWNER_PERMISSION_LAB` | Chưa có phê duyệt thì không tạo grant mới |
| Cấu trúc DAC | Single Values, một criterion `AUTH_SCOPE` | Không trộn quy tắc Operator and Values |
| Ảnh fact | `SYN_FACT_C17` | Không so hai ảnh fact khác nhau như một lần kiểm |
| Cửa công bố | Đủ dữ liệu, metadata, quyền và runtime | PASS fixture không tự mở cửa này |

`SOURCE_SYSTEM`, `CLIENT` và `COMPANY` là miền định danh của fixture, không khẳng định mọi đối tượng SAP thật có cùng khóa. Khi nhận object thực tế, người phụ trách phải xác nhận miền định danh đúng của company và cách nó đi tới cột trong output cần bảo vệ.

### 1.3 Quyền tạo object khác quyền nhìn dữ liệu

Quyền vào Data Builder, quyền tạo DAC, quyền đọc permissions entity và quyền tiêu thụ protected view phục vụ những việc khác nhau. Một người chỉ cần xem báo cáo không vì vậy mà cần quyền sửa nguồn quyền. Người kiểm thiết kế cũng không mặc nhiên được xuất toàn bộ danh sách cấp quyền.

Tài liệu SAP phân biệt privilege và mức permission, cùng phạm vi global/scoped. Trong bài, chỉ ghi vai trò chịu trách nhiệm và bằng chứng cần có; không đề xuất cấp vai trò quản trị rộng để “cho bài chạy được”. Nếu thiếu quyền cần thiết, bàn giao cho chủ có thẩm quyền và giữ phần nghiệm thu chưa chứng minh ở UNKNOWN/HOLD. [SAP: Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md)

## 2. Thiết kế permissions entity không làm rộng quyền

### 2.1 Danh tính phải đúng định dạng của đường đọc

`alice.lab` và `Alice.lab` là hai chuỗi khác nhau trong hợp đồng này. `alice.lab ` có khoảng trắng cuối là giá trị không hợp lệ, không phải tên khác được tự động sửa thành Alice. Tất cả persona là định danh giả, không phải tài khoản có thể dùng đăng nhập.

Trước khi thiết kế thật, cần có bằng chứng định danh được chuyển tới đường tiêu thụ. Không suy từ display name, tên máy, người tạo model hoặc tên ghi trên ảnh. Nếu một đường đọc dùng danh tính kỹ thuật được duyệt thay vì danh tính cá nhân, phải có hợp đồng và expected riêng; không dùng danh sách cấp quyền cho cá nhân để kết luận cho một connection chia sẻ.

Bài không dùng thuộc tính IdP làm identifier, không dùng technical user và không minh họa đăng nhập thay người khác. Việc mô phỏng string `alice.lab` trong mảng không phải impersonation trên SAP. Tên cột `USER_ID` chỉ mang nghĩa identifier theo hợp đồng đã nêu.

### 2.2 Giữ miền công ty trong một criterion tường minh

Trong fixture, mã `VN10` xuất hiện ở ba miền khác nhau:

- `S4A / 100 / VN10`;
- `S4B / 100 / VN10`;
- `S4A / 200 / VN10`.

Một quyền cho miền thứ nhất không bao gồm hai miền còn lại. Để minh họa Single Values mà không làm mơ hồ tổ hợp nhiều cột, bài dùng **một criterion tổng hợp** `AUTH_SCOPE`. Quy tắc mã hóa lab là:

`AUTH_SCOPE = sourceSystem + "|" + client + "|" + company`

Đây là quy tắc tự thiết kế của bài, không phải hàm hay schema DAC mặc định của SAP. Cả ba thành phần phải là chuỗi không rỗng; system/company chỉ chứa chữ hoa hoặc số, client có đúng ba chữ số; dấu `|` không được phép nằm trong thành phần. `0010` phải giữ đủ số 0 đầu. Không ép company sang số, không bỏ client, không gom system bằng tên nhãn.

Nếu tổ chức chọn criterion ghép ở môi trường thật, phải chốt encoding, kiểu/độ dài, miền giá trị, chất lượng và việc tạo cùng giá trị ở hai phía. Nếu chọn nhiều criteria riêng thay thế, phải kiểm đúng ngữ nghĩa tổ hợp bằng tài liệu phiên bản và phép đọc có quyền; không suy luận rằng các danh sách đơn lẻ luôn giữ được cặp được duyệt.

### 2.3 Hình dạng dữ liệu ở từng tầng

| Tầng | Grain | Cột chính | Trách nhiệm |
|---|---|---|---|
| Hồ sơ quyết định | Một quyết định cấp hoặc thu hồi quyền | permissionId, user, scope, trạng thái, hiệu lực, approval | Chủ nguồn quyền xác nhận |
| Ảnh quyền đã chốt | Tập quyết định tại một snapshot | snapshotId, cut và các dòng nguyên bản | Không sửa lịch sử cho khớp expected |
| Permissions entity H1 | Một cặp USER_ID–AUTH_SCOPE đang có hiệu lực | USER_ID, AUTH_SCOPE | Chỉ chiếu các grant hợp lệ theo hợp đồng |
| Định nghĩa DAC | Một object với structure và criterion đã chọn | Single Values, Identifier Column, AUTH_SCOPE | Không chứa dữ liệu giả thay nguồn |
| Protected output | Một dòng chứng từ cùng AUTH_SCOPE đúng | khóa chứng từ, payload, criterion | Mapping không được đổi grain |
| Kết quả consumer | Tập con fact cho danh tính và phạm vi đã chốt | khóa/payload đúng C17 | Nghiệm thu theo expected riêng |

Hồ sơ nguồn có `validFrom`, `validTo`, `state` và `revokedAt`; những cột này **không tự trở thành điều kiện DAC chỉ vì có mặt trong bảng**. Trong thiết kế lab, bước tạo permissions entity tính tập grant có hiệu lực tại T0 trước khi cung cấp hai cột cho DAC. Thực thi thời gian thật cần thiết kế cập nhật, quan sát và nghiệm thu riêng; bài không tuyên bố SAP tự áp công thức thời gian này.

### 2.4 Không lấy sự thiếu thông tin làm quyền rộng

Các trường hợp sau đều không được đổi thành “mọi công ty”:

- không tìm thấy identity;
- company NULL hoặc chuỗi rỗng;
- thiếu một phần scope;
- chưa có hồ sơ approval;
- lỗi đọc nguồn quyền;
- chưa biết phiên bản permissions entity đang dùng.

Trong phép lọc Single Values của mô hình, người không có grant được nhận tập rỗng. Nhưng nguồn quyền lỗi không được giả thành một lần kiểm thành công với tập rỗng: ở cấp vận hành, đó là thiếu bằng chứng và phải giữ HOLD. Tập rỗng hợp lệ và truy vấn thất bại là hai kết quả khác nhau.

## 3. Fixture độc lập: nguồn quyền và chứng từ

### 3.1 Mốc và quy ước chung

Dùng đúng các quy ước sau để người khác tính lại được:

- Fact snapshot `SYN_FACT_C17` bất biến.
- Phạm vi báo cáo là `2026-11-01 <= postingDate < 2026-12-01`.
- T0=`2026-12-17T02:00:00Z`; ảnh quyền `SYN_PERM_H1` được xác nhận cho mốc này.
- Khoảng hiệu lực grant lab là `[validFrom, validTo)`, lấy đầu, không lấy cuối.
- `revokedAt <= T0` làm grant không còn hiệu lực, kể cả validTo vẫn ở tương lai.
- Chỉ state `APPROVED`, approvalId không rỗng và đủ dữ kiện mới có thể được đưa vào entity.
- `signedMinor` là số nguyên có dấu. VND dùng scale 0; USD dùng scale 2. Không cộng hai currency.
- Các nhãn F01, P01 chỉ giúp đọc bảng; khóa nghiệp vụ không được thay bằng nhãn.

Mốc T0 là mốc đánh giá quyền, không phải ngày của chứng từ. Một grant còn hiệu lực ở tháng 12 có thể cho xem các chứng từ tháng 11 nếu hợp đồng sản phẩm đã duyệt như vậy. Bài không tự thêm điều kiện “quyền phải có hiệu lực tại postingDate”. Đó sẽ là chính sách khác cần expected khác.

### 3.2 Bảng fact C17

Mọi dòng dùng ledger `0L`, fiscalYear `2026`, item `001`, trừ F02 dùng item `002`. Khóa đầy đủ là `sourceSystem/client/ledger/company/fiscalYear/document/item`. Các mã document có số 0 đầu.

| Nhãn | System | Client | Company | Document | Item | Posting date | Currency | signedMinor |
|---|---|---|---|---|---|---|---|---:|
| F01 | S4A | 100 | VN10 | 000001 | 001 | 2026-11-01 | VND | 1200000 |
| F02 | S4A | 100 | VN10 | 000001 | 002 | 2026-11-02 | VND | -200000 |
| F03 | S4A | 100 | VN10 | 000002 | 001 | 2026-11-03 | VND | 0 |
| F04 | S4A | 100 | VN20 | 000003 | 001 | 2026-11-04 | VND | 500000 |
| F05 | S4A | 100 | VN20 | 000004 | 001 | 2026-11-05 | VND | -50000 |
| F06 | S4A | 100 | US10 | 000005 | 001 | 2026-11-06 | USD | 12345 |
| F07 | S4A | 100 | US10 | 000006 | 001 | 2026-11-07 | USD | -345 |
| F08 | S4B | 100 | VN10 | 000007 | 001 | 2026-11-08 | VND | 700000 |
| F09 | S4A | 200 | VN10 | 000008 | 001 | 2026-11-09 | VND | 900000 |
| F10 | S4A | 100 | 0010 | 000009 | 001 | 2026-11-10 | VND | 250000 |
| F11 | S4A | 100 | VN20 | 000010 | 001 | 2026-11-11 | VND | 100000 |
| F12 | S4A | 100 | US10 | 000011 | 001 | 2026-11-12 | USD | 0 |
| F13 | S4A | 100 | VN10 | 000012 | 001 | 2026-12-01 | VND | 300000 |
| F14 | S4A | 100 | VN99 | 000013 | 001 | 2026-11-14 | VND | 60000 |

Có 14 dòng toàn snapshot, 13 dòng tháng 11. F13 nằm ngoài kỳ, không phải dòng bị DAC từ chối. F14 nằm trong kỳ nhưng không persona nào được cấp scope VN99. Phân biệt hai lý do này giúp không dùng một filter ngày để che thiếu kiểm quyền.

### 3.3 Hồ sơ cấp quyền H1

Mặc định mọi dòng có `validFrom=2026-12-01T00:00:00Z`, `validTo=2027-01-01T00:00:00Z`. Riêng P10 bắt đầu `2026-12-18T00:00:00Z` và vẫn kết thúc `2027-01-01T00:00:00Z`. P11 hết hạn đúng `2026-12-17T00:00:00Z`. State và thời điểm thu hồi giữ theo bảng; dấu `—` nghĩa NULL. ApprovalId của P01–P11 lần lượt là `APR01`–`APR11`; P12 chưa có approval.

| Permission | USER_ID | AUTH_SCOPE | State | Ngoại lệ thời gian/trạng thái |
|---|---|---|---|---|
| P01 | alice.lab | S4A\|100\|VN10 | APPROVED | — |
| P02 | bob.lab | S4A\|100\|VN20 | APPROVED | — |
| P03 | bob.lab | S4A\|100\|0010 | APPROVED | — |
| P04 | clara.lab | S4A\|100\|US10 | APPROVED | — |
| P05 | clara.lab | S4B\|100\|VN10 | APPROVED | — |
| P06 | dung.lab | S4A\|200\|VN10 | APPROVED | — |
| P07 | lead.lab | S4A\|100\|VN10 | APPROVED | — |
| P08 | lead.lab | S4A\|100\|VN20 | APPROVED | — |
| P09 | alice.lab | S4A\|100\|VN20 | APPROVED | revokedAt=2026-12-17T01:00:00Z |
| P10 | bob.lab | S4A\|100\|US10 | APPROVED | validFrom=2026-12-18T00:00:00Z |
| P11 | clara.lab | S4A\|100\|VN20 | APPROVED | validTo=2026-12-17T00:00:00Z |
| P12 | dung.lab | S4A\|100\|VN10 | PENDING | approvalId=NULL |

P09 đã từng được duyệt nhưng không còn grant ở T0. P10 chưa có hiệu lực. P11 hết hạn. P12 chưa được duyệt. Bốn dòng này vẫn phải còn trong lịch sử nguồn; không được xóa chúng khỏi biên bản rồi nói nguồn chỉ có tám quyết định.

### 3.4 Permissions entity kỳ vọng

Ảnh H1 phải cung cấp đúng tám cặp dưới đây. Đây là expected nhập độc lập từ quyết định nguồn, không lấy từ kết quả hàm lọc rồi tự gọi nó là chuẩn.

| USER_ID | AUTH_SCOPE |
|---|---|
| alice.lab | S4A\|100\|VN10 |
| bob.lab | S4A\|100\|VN20 |
| bob.lab | S4A\|100\|0010 |
| clara.lab | S4A\|100\|US10 |
| clara.lab | S4B\|100\|VN10 |
| dung.lab | S4A\|200\|VN10 |
| lead.lab | S4A\|100\|VN10 |
| lead.lab | S4A\|100\|VN20 |

Không có grant cho `none.lab`, `service.lab`, `Alice.lab` hoặc mã rỗng. Không có một dòng chung đại diện cho tất cả người dùng. Fixture không chứa wildcard và không dùng nhánh mặc định cho phép mọi scope.

### 3.5 Expected đọc theo persona

| Persona ở T0 | Nhãn fact được thấy trong tháng 11 | Dòng/khóa | Tổng VND minor | Tổng USD minor |
|---|---|---:|---:|---:|
| alice.lab | F01,F02,F03 | 3 | 1000000 | không có nhóm |
| bob.lab | F04,F05,F10,F11 | 4 | 800000 | không có nhóm |
| clara.lab | F06,F07,F08,F12 | 4 | 700000 | 12000 |
| dung.lab | F09 | 1 | 900000 | không có nhóm |
| lead.lab | F01,F02,F03,F04,F05,F11 | 6 | 1550000 | không có nhóm |
| none.lab | không có | 0 | không có nhóm | không có nhóm |
| service.lab | không có | 0 | không có nhóm | không có nhóm |

“Không có nhóm USD” khác với “đã xác nhận có giao dịch USD và tổng bằng 0”. Clara phải thấy cả F12 có giá trị 0; Alice không có dòng USD nào. Khi trình bày giao diện có thể hiển thị số 0 theo quy ước, nhưng hồ sơ kiểm phải giữ được sự khác biệt về hiện diện khóa và currency.

Không cộng các hàng persona để tính tổng doanh thu: Lead chồng quyền với Alice và Bob. Tổng theo persona là các sản phẩm độc lập, không phải các partition rời nhau của toàn fact.

## 4. Bản thiết kế DAC và mapping cần kiểm

### 4.0 Sơ đồ cổng kiểm từ nguồn quyền đến consumer

Sơ đồ mô tả thứ tự lập bằng chứng, không phải một task chain được tạo hoặc chạy trong tenant. Nhánh thất bại giữ HOLD để chủ có thẩm quyền xác minh, không tự bổ sung grant cho khớp kết quả mong muốn.

```mermaid
flowchart TD
    A["Chốt nguồn duyệt H1 cùng instant T0"] --> B["Kiểm identity namespace approval và thời gian"]
    B --> C{"Nguồn quyền đủ và hợp lệ?"}
    C -- Chưa --> H["HOLD: giao owner bổ sung bằng chứng"]
    C -- Có --> D["Tạo projection tám cặp và so exact expected"]
    D --> E{"Cặp quyền đúng và duy nhất?"}
    E -- Không --> H
    E -- Có --> F["Chốt Single Values identifier và criterion"]
    F --> G["Map AUTH_SCOPE đúng bộ ba ở protected output"]
    G --> I["Đối chiếu từng persona theo khóa payload và currency"]
    I --> J{"Đủ scope không thiếu không lặp không sai?"}
    J -- Không --> H
    J -- Có --> K["PASS riêng fixture H1 tại T0"]
    K --> L["Kiểm runtime identity và thu hồi tại consumer riêng"]
    L --> M["Chưa đủ bằng chứng thì HOLD phát hành"]
    H --> M
```

### 4.1 Chọn cấu trúc và đối tượng nguồn

Phiếu thiết kế lab ghi:

- Tên kỹ thuật dự kiến: `DAC_LAB_SCOPE_SINGLE`.
- Loại space dự kiến: standard space dùng SAP HANA, không phải file space.
- Structure: `Single Values`.
- Permissions Entity: `V_LAB_PERMISSION_H1`, là projection đã kiểm từ H1.
- Identifier Column: `USER_ID`.
- Criteria: đúng một cột `AUTH_SCOPE`.
- Không bật cơ chế identifier từ thuộc tính IdP trong thiết kế này.
- Owner: vai trò chịu trách nhiệm, không dùng tài khoản thật trong bài.

Các nhãn object trên là sản phẩm thiết kế, chưa tồn tại trên tenant. Tài liệu SAP hiện không hỗ trợ DAC cho file spaces; nguồn quyền chia sẻ từ space khác cần được đóng gói trong view tại space nhận trước khi dùng như permissions entity. Kiến trúc cụ thể phải được xác minh theo phiên bản và quyền của môi trường được giao. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md)

Phần quyền lọc dòng không thay thế việc cách ly vai trò xây mô hình và vai trò tiêu thụ. Không coi mọi người ở authoring space là đối tượng đã bị giới hạn giống consumer cuối. Trong kế hoạch nghiệm thu, nêu rõ ranh giới space và đường tiêu thụ được phép; không hướng dẫn hoặc thử bất kỳ cách truy cập ngoài phạm vi được duyệt.

### 4.2 Bảng mapping hai phía

| Nguồn/đích logic | Cột | Kiểu và nghĩa | Phép kiểm bắt buộc |
|---|---|---|---|
| Hồ sơ nguồn quyền | sourceSystem, client, company | Ba chuỗi thuộc domain đã chốt | Không NULL, không biến đổi alias ngầm |
| Permissions projection | USER_ID | Identity chính xác của persona | Đúng hợp đồng identifier, không trim/lower tự động |
| Permissions projection | AUTH_SCOPE | Token cùng encoding lab | Đúng bộ ba, không còn P09–P12 |
| Output fact cần bảo vệ | sourceSystem, client, company | Miền của từng chứng từ | Không dùng nhãn company hoặc company tổng hợp |
| Output fact cần bảo vệ | AUTH_SCOPE | Token tạo theo cùng quy tắc | So với namespace gốc từng dòng |
| DAC criterion | AUTH_SCOPE | Một Single Value | Map tới đúng AUTH_SCOPE ở output |

Tên cột giống nhau chỉ là điều kiện thuận tiện, không chứng minh mapping đúng. Một calculated column tên `AUTH_SCOPE` nhưng bỏ client vẫn sai. Đặc biệt F09 có company VN10 nhưng client 200, không được xuất hiện trong kết quả Alice.

Tài liệu áp DAC cho graphical/SQL view yêu cầu map cột object vào từng criterion đã định nghĩa. Việc chọn DAC ở output và mapping là bước riêng với việc tạo DAC. Người rà soát phải đọc cả hai, đồng thời ghi nhận những DAC đi qua sources hoặc dimensions nếu có; bài chỉ mô hình hóa một DAC trực tiếp. [SAP: Apply a Data Access Control to a Graphical or SQL View](https://raw.githubusercontent.com/SAP-docs/sap-datasphere/main/docs/Acquiring-Preparing-Modeling-Data/apply-a-data-access-control-to-a-graphical-or-sql-view-8f79fc8.md)

### 4.3 Từ thao tác giao diện đến hồ sơ được duyệt

Đây là trình tự **đọc bản thiết kế**, không thực hiện tạo hoặc deploy trong bài:

1. Xác nhận object nguồn và snapshot quyền có đúng owner, schema và phạm vi.
2. Đối chiếu danh sách tám cặp expected với permissions projection, gồm hai chiều thiếu/thừa.
3. Đọc Structure, Identifier Column và criterion của DAC dự kiến; đối chiếu phiếu mapping.
4. Đọc output object định bảo vệ và cột criterion còn hiện diện tại grain cần dùng.
5. Chốt tên object, mapping và phiên bản thiết kế trong phiếu thay đổi được cấp quyền.
6. Khi người có thẩm quyền thực hiện trong quy trình riêng, phải có bằng chứng runtime của cả DAC lẫn protected object; không lấy bản draft làm runtime.
7. Đọc dữ liệu qua đúng đường consumer được phép, so persona positives và expected deny, đủ kỳ và khóa; không dựa một ảnh preview.

Save và Deploy không đồng nghĩa: Save giữ định nghĩa design-time, còn Deploy tạo/cập nhật bản runtime. Tình huống này chưa làm cả hai trên SAP. Một dòng `Deployed` được tự điền vào biên bản sẽ là bằng chứng sai, không phải cách hoàn tất bài. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

### 4.4 Kiểm đúng việc bảo toàn chứng từ

Với tập quyền đã duyệt, phép lọc nên trả mỗi dòng fact được phép đúng một lần. Đừng biến permissions entity thành một phép enrichment có thể nhân fact theo số dòng grant. Có thể có nhiều quyết định lịch sử cùng chỉ tới một cặp nhưng projection hiện hành phải có grain rõ. Nếu có bản sao trong projection, giữ HOLD cấu trúc để chủ nguồn xử lý; không dùng DISTINCT ở cuối báo cáo để che việc chưa hiểu grain.

Trong mô hình của bài, quyền được kiểm theo tồn tại cặp đã duyệt và từng fact giữ nguyên payload. Oracle không mô phỏng query plan hoặc cách SAP thực thi DAC. Cần đo và chứng minh semantics trên đúng đường được hỗ trợ thay vì quy mọi lỗi đếm dòng thành hành vi mặc định của sản phẩm.

## 5. Oracle tổng hợp trong bộ nhớ

Mã sau tự chứa, không cần thư viện ngoài. Chạy bằng JavaScript hỗ trợ các hàm chuẩn của ngôn ngữ. Nó không dùng thông tin thật và không có lệnh mạng, ghi file, SQL, API, đăng nhập hoặc chỉnh quyền. Người học có thể tính trước các hàng ở mục 3.5 rồi mới chạy để tự đối chiếu.

`compile` kiểm nguồn có cấu trúc hợp lệ, rồi lấy grant đang hiệu lực theo hợp đồng lab. `read` chỉ tạo tập con của mảng fact. `check` so expected và actual theo khóa, multiplicity, payload, scope và currency. Mô hình dùng H1 tại T0; H2 ở phần cuối là ca độc lập để thử thu hồi P01.

```javascript
'use strict';
const assert = (ok, label) => { if (!ok) throw new Error(label); };
const clone = x => JSON.parse(JSON.stringify(x));
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const ids = new Set(['alice.lab','bob.lab','clara.lab','dung.lab','lead.lab',
  'none.lab','service.lab']);
const T0 = '2026-12-17T02:00:00Z';
const T1 = '2026-12-17T03:00:00Z';
const lo = '2026-11-01', hi = '2026-12-01';
function scope(s,c,co) {
  assert(typeof s==='string' && /^[A-Z0-9]+$/.test(s),'SCOPE_SYSTEM');
  assert(typeof c==='string' && /^[0-9]{3}$/.test(c),'SCOPE_CLIENT');
  assert(typeof co==='string' && /^[A-Z0-9]+$/.test(co),'SCOPE_COMPANY');
  return [s,c,co].join('|');
}
const rawFacts = [
 ['F01','S4A','100','VN10','000001','001','2026-11-01','VND',1200000],
 ['F02','S4A','100','VN10','000001','002','2026-11-02','VND',-200000],
 ['F03','S4A','100','VN10','000002','001','2026-11-03','VND',0],
 ['F04','S4A','100','VN20','000003','001','2026-11-04','VND',500000],
 ['F05','S4A','100','VN20','000004','001','2026-11-05','VND',-50000],
 ['F06','S4A','100','US10','000005','001','2026-11-06','USD',12345],
 ['F07','S4A','100','US10','000006','001','2026-11-07','USD',-345],
 ['F08','S4B','100','VN10','000007','001','2026-11-08','VND',700000],
 ['F09','S4A','200','VN10','000008','001','2026-11-09','VND',900000],
 ['F10','S4A','100','0010','000009','001','2026-11-10','VND',250000],
 ['F11','S4A','100','VN20','000010','001','2026-11-11','VND',100000],
 ['F12','S4A','100','US10','000011','001','2026-11-12','USD',0],
 ['F13','S4A','100','VN10','000012','001','2026-12-01','VND',300000],
 ['F14','S4A','100','VN99','000013','001','2026-11-14','VND',60000]
];
const facts = rawFacts.map(([id,system,client,company,document,item,date,currency,amount])=>
 ({id,system,client,company,document,item,date,currency,amount,ledger:'0L',year:'2026',
   authScope:scope(system,client,company)}));
const rawGrants = [
 ['P01','alice.lab','S4A','100','VN10'],
 ['P02','bob.lab','S4A','100','VN20'],
 ['P03','bob.lab','S4A','100','0010'],
 ['P04','clara.lab','S4A','100','US10'],
 ['P05','clara.lab','S4B','100','VN10'],
 ['P06','dung.lab','S4A','200','VN10'],
 ['P07','lead.lab','S4A','100','VN10'],
 ['P08','lead.lab','S4A','100','VN20'],
 ['P09','alice.lab','S4A','100','VN20'],
 ['P10','bob.lab','S4A','100','US10'],
 ['P11','clara.lab','S4A','100','VN20'],
 ['P12','dung.lab','S4A','100','VN10']
];
const grants = rawGrants.map(([id,user,system,client,company],i)=>({
 id,user,system,client,company,state:i===11?'PENDING':'APPROVED',
 approval:i===11?null:'APR'+String(i+1).padStart(2,'0'),
 from:i===9?'2026-12-18T00:00:00Z':'2026-12-01T00:00:00Z',
 to:i===10?'2026-12-17T00:00:00Z':'2027-01-01T00:00:00Z',
 revoked:i===8?'2026-12-17T01:00:00Z':null
}));
function instant(s) {
 assert(typeof s==='string' && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(s),
   'INSTANT_FORMAT');
 const n=Date.parse(s); assert(Number.isFinite(n),'INSTANT_INVALID'); return n;
}
function validateGrantRows(rows) {
 const p=new Set();
 for(const r of rows) {
  assert(typeof r.id==='string' && r.id.length>0 && !p.has(r.id),'PERMISSION_ID');
  p.add(r.id);
  assert(ids.has(r.user),'IDENTIFIER_UNAPPROVED');
  scope(r.system,r.client,r.company);
  assert(['APPROVED','PENDING'].includes(r.state),'STATE_INVALID');
  assert(instant(r.from)<instant(r.to),'INTERVAL_INVALID');
  if(r.revoked!==null) instant(r.revoked);
  if(r.state==='APPROVED')
   assert(typeof r.approval==='string' && r.approval.length>0,'APPROVAL_MISSING');
 }
}
function validateEntity(e) {
 const pairs=new Set();
 for(const r of e) {
  assert(ids.has(r.user),'ENTITY_USER');
  const a=r.authScope.split('|');
  assert(a.length===3 && scope(...a)===r.authScope,'ENTITY_SCOPE');
  const k=JSON.stringify([r.user,r.authScope]);
  assert(!pairs.has(k),'ENTITY_DUPLICATE_PAIR'); pairs.add(k);
 }
}
function compile(rows,cut) {
 validateGrantRows(rows); const t=instant(cut);
 const e=rows.filter(r=>r.state==='APPROVED' && instant(r.from)<=t && t<instant(r.to)
  && (r.revoked===null || t<instant(r.revoked)))
  .map(r=>({user:r.user,authScope:scope(r.system,r.client,r.company)}));
 validateEntity(e); return e;
}
function key(r) {
 const a=[r.system,r.client,r.ledger,r.company,r.year,r.document,r.item];
 assert(a.every(x=>typeof x==='string' && x.length>0),'FACT_KEY');
 return JSON.stringify(a);
}
function validateFacts(rows) {
 const ks=new Set();
 for(const r of rows) {
  const k=key(r); assert(!ks.has(k),'FACT_DUPLICATE');ks.add(k);
  assert(['VND','USD'].includes(r.currency),'CURRENCY');
  assert(Number.isSafeInteger(r.amount),'AMOUNT');
  assert(/^\d{4}-\d{2}-\d{2}$/.test(r.date),'DATE');
  assert(r.authScope===scope(r.system,r.client,r.company),'FACT_SCOPE_MAPPING');
 }
}
function inPeriod(r,a=lo,b=hi) { return a<=r.date && r.date<b; }
function read(rows,e,user,a=lo,b=hi) {
 validateFacts(rows); validateEntity(e);
 assert(typeof user==='string' && user.length>0,'CURRENT_IDENTIFIER_UNKNOWN');
 const allowed=new Set(e.filter(r=>r.user===user).map(r=>r.authScope));
 return clone(rows.filter(r=>inPeriod(r,a,b) && allowed.has(r.authScope)));
}
const approvedPairs = [
 ['alice.lab','S4A|100|VN10'],['bob.lab','S4A|100|VN20'],
 ['bob.lab','S4A|100|0010'],['clara.lab','S4A|100|US10'],
 ['clara.lab','S4B|100|VN10'],['dung.lab','S4A|200|VN10'],
 ['lead.lab','S4A|100|VN10'],['lead.lab','S4A|100|VN20']
];
const E0=approvedPairs.map(([user,authScope])=>({user,authScope}));
const expectedIds={
 'alice.lab':['F01','F02','F03'], 'bob.lab':['F04','F05','F10','F11'],
 'clara.lab':['F06','F07','F08','F12'], 'dung.lab':['F09'],
 'lead.lab':['F01','F02','F03','F04','F05','F11'],
 'none.lab':[], 'service.lab':[], 'Alice.lab':[]
};
const expectedTotals={
 'alice.lab':{VND:1000000}, 'bob.lab':{VND:800000},
 'clara.lab':{USD:12000,VND:700000}, 'dung.lab':{VND:900000},
 'lead.lab':{VND:1550000}, 'none.lab':{}, 'service.lab':{}, 'Alice.lab':{}
};
const order=x=>[...x].sort();
const signature=e=>order(e.map(r=>JSON.stringify([r.user,r.authScope])));
function totals(rows) {
 const sums={}; for(const r of rows) sums[r.currency]=(sums[r.currency]||0)+r.amount;
 return Object.fromEntries(Object.entries(sums).sort(([a],[b])=>a.localeCompare(b)));
}
function payload(r) {
 return JSON.stringify([r.date,r.currency,r.amount,r.authScope]);
}
function check(actual,expected) {
 const bags=rows=>{
  const m=new Map();for(const r of rows){const k=key(r);const a=m.get(k)||[];
   a.push(r);m.set(k,a);}return m;
 };
 const A=bags(actual),E=bags(expected);
 const missing=[...E.keys()].filter(k=>!A.has(k)).length;
 const extra=[...A.keys()].filter(k=>!E.has(k)).length;
 let copies=0,changed=0;
 for(const [k,a] of A){copies+=Math.max(0,a.length-1);
  if(a.length===1 && E.has(k) && E.get(k).length===1 &&
    payload(a[0])!==payload(E.get(k)[0])) changed++;
 }
 return {rows:actual.length,missing,extra,copies,changed,
  totals:totals(actual),pass:missing===0&&extra===0&&copies===0&&changed===0};
}
const expected=user=>clone(facts.filter(r=>(expectedIds[user]||[]).includes(r.id)));
const e=compile(grants,T0);
assert(same(signature(e),signature(E0)),'H1_ENTITY_EXACT');
assert(e.length===8 && grants.length===12,'H1_COUNTS');
assert(facts.filter(r=>inPeriod(r)).length===13,'PERIOD_COUNT');
assert(same(totals(facts.filter(r=>inPeriod(r))),{USD:12000,VND:3460000}),
 'FULL_SCOPE_TOTALS');
for(const user of Object.keys(expectedIds)) {
 const a=read(facts,e,user),x=expected(user),q=check(a,x);
 assert(q.pass && same(order(a.map(r=>r.id)),order(expectedIds[user])),user+'_KEYS');
 assert(same(totals(a),expectedTotals[user]),user+'_TOTALS');
 assert(a.every(r=>E0.some(g=>g.user===user && g.authScope===r.authScope)),
  user+'_NO_UNAPPROVED_SCOPE');
}
const alice=read(facts,e,'alice.lab');
const noZero=alice.filter(r=>r.id!=='F03');
assert(same(totals(noZero),totals(alice)) && check(noZero,expected('alice.lab')).missing===1,
 'N1_LOST_ZERO');
const zeroSwap=clone(alice);zeroSwap[2]={...facts.find(r=>r.id==='F14'),amount:0};
assert(same(totals(zeroSwap),totals(alice)),'N2_TOTALS_HIDE_LEAK');
assert(check(zeroSwap,expected('alice.lab')).missing===1 &&
 check(zeroSwap,expected('alice.lab')).extra===1,'N2_KEYS_CATCH_LEAK');
assert(zeroSwap.some(r=>!E0.some(g=>g.user==='alice.lab'&&g.authScope===r.authScope)),
 'N2_ALLOWLIST_CATCHES_ZERO');
const compensating=clone(alice);compensating[0].amount+=100;compensating[1].amount-=100;
assert(same(totals(compensating),totals(alice)) &&
 check(compensating,expected('alice.lab')).changed===2,'N3_PAYLOAD');
const copied=clone(alice);copied.push(clone(alice[2]));
assert(same(totals(copied),totals(alice)) && check(copied,expected('alice.lab')).copies===1,
 'N4_ZERO_COPY');
function throws(fn,label){let yes=false;try{fn();}catch(_){yes=true;}assert(yes,label);}
throws(()=>validateEntity([...e,clone(e[0])]),'N5_PAIR_DUPLICATE');
const badMapping=clone(facts);badMapping.find(r=>r.id==='F09').authScope='S4A|100|VN10';
throws(()=>read(badMapping,e,'alice.lab'),'N6_CLIENT_MAPPING');
const badId=clone(grants);badId[0].user='alice.lab ';
throws(()=>compile(badId,T0),'N7_IDENTITY_WHITESPACE');
const missingApproval=clone(grants);missingApproval[0].approval=null;
throws(()=>compile(missingApproval,T0),'N8_APPROVAL');
throws(()=>scope('S4A','100','A|B'),'N9_DELIMITER');
const nullAmount=clone(facts);nullAmount[0].amount=null;
throws(()=>read(nullAmount,e,'alice.lab'),'N10_NULL_AMOUNT');
throws(()=>read(facts,e,''),'N11_UNKNOWN_IDENTITY');
const dupeFact=[...facts,clone(facts[0])];
throws(()=>read(dupeFact,e,'alice.lab'),'N12_FACT_DUPLICATE');
const h2=clone(grants);h2[0].revoked=T1;
const e1=compile(h2,T1),expectedH2=E0.filter(g=>g.user!=='alice.lab');
assert(e1.length===7 && same(signature(e1),signature(expectedH2)),'H2_ENTITY');
assert(read(facts,e1,'alice.lab').length===0,'H2_REVOKED_AT_BOUNDARY');
assert(read(facts,e,'alice.lab').length===3,'N13_STALE_H1_STILL_HAS_ROWS');
assert(!same(signature(e),signature(expectedH2)),'N13_STALE_ENTITY_CAUGHT');
assert(compile(grants,'2026-12-16T23:59:59Z').some(g=>g.user==='clara.lab'&&
 g.authScope==='S4A|100|VN20'),'BEFORE_EXPIRY');
assert(!compile(grants,'2026-12-17T00:00:00Z').some(g=>g.user==='clara.lab'&&
 g.authScope==='S4A|100|VN20'),'AT_EXPIRY');
assert(read(facts,e,'alice.lab','2026-10-01','2026-11-01').length===0,'EMPTY_OCTOBER');
assert(same(read(facts,e,'alice.lab','2026-12-01','2027-01-01').map(r=>r.id),['F13']),
 'DECEMBER_SEPARATE_SCOPE');
const oldContext={fact:'SYN_FACT_C17',permission:'SYN_PERM_H1',cut:T0};
const newContext={fact:'SYN_FACT_C17',permission:'SYN_PERM_H2',cut:T1};
assert(!same(oldContext,newContext),'N14_CONTEXT_MISMATCH');
const reverse=read([...facts].reverse(),[...e].reverse(),'bob.lab');
assert(check(reverse,expected('bob.lab')).pass,'ORDER_INVARIANCE');
console.log('H1=8 pairs; fact scope=13; H2=7 pairs');
for(const u of Object.keys(expectedIds)) console.log(u,expectedIds[u].length,totals(read(facts,e,u)));
console.log('ALL_SYNTHETIC_DAC_ASSERTIONS_PASSED');
```

### 5.1 Đọc kết quả chứ không chỉ nhìn dòng PASS

Có ba invariant độc lập:

- **Entity exactness:** H1 chứa đúng tám cặp đã duyệt, không chỉ có tám dòng bất kỳ.
- **Authorization subset:** mọi dòng được trả nằm trong scope được phép cho đúng persona.
- **Business equality:** tập được phép phải đủ khóa, đúng payload và không lặp; lọc quá ít cũng là lỗi sản phẩm.

Một kết quả không rò scope nhưng thiếu F03 vẫn không đạt hợp đồng chi tiết. Một kết quả khớp tổng VND nhưng thay F03 bằng dòng VN99 bằng 0 là lỗi quyền. Một kết quả đủ các scope nhưng đổi dấu hai amount bù nhau là lỗi payload. Vì vậy không có một con số count hay sum đủ thay ba invariant.

Oracle dùng `expectedIds` nhập độc lập để xác định khóa cần có; payload chuẩn lấy từ fact C17 bất biến sau khi fact này đã được kiểm. Điều này phù hợp mục tiêu kiểm quyền và bảo toàn dữ liệu của lab, nhưng chưa chứng minh fact C17 đúng với hệ thống kế toán nguồn. Nếu nhiệm vụ bao gồm nghiệm thu nguồn, phải có hồ sơ nguồn và đối soát khác, không gọi oracle này là bằng chứng cho mọi tầng.

### 5.2 Những gì mã chưa chứng minh

Mã không mô phỏng xác thực, session, collation database, query optimizer, cache, nhiều DAC đồng thời, đường share xuyên space, persistence, export, OData hoặc SAC. Nó cũng không chứng minh thời gian từ lúc chủ nguồn thu hồi đến lúc mọi consumer thật quan sát được thay đổi. T1 chỉ tính một ảnh H2 mới trong mảng.

`Date.parse` trong đoạn minh họa phục vụ bộ timestamp ISO cố định đã cho, không phải bộ xác thực lịch tổng quát cho mọi dữ liệu nhập. Tương tự, quy tắc ngày fact chỉ đủ cho fixture đã kiểm, không thay các kiểm lịch/thời gian trong một pipeline thật.

Thông báo PASS có nghĩa các ca tổng hợp đã vượt assert. Không được sửa thành “DAC đã hoạt động trên SAP”. Không có quyền hoặc mật khẩu nào đã được tạo bởi đoạn mã.

## 6. Ma trận thử cần giữ trong hồ sơ

| Ca độc lập | Thay đổi so với baseline | Bằng chứng phải giữ | Kết luận lab |
|---|---|---|---|
| A | H1 đúng, Alice đúng | P01 cùng tám cặp; F01/F02/F03 | PASS fixture T0 |
| B | Alice thiếu F03 | Count 2, thiếu một khóa, tổng vẫn 1000000 | HOLD tính đầy đủ |
| C | Thay F03 bằng F14 nhưng amount=0 | Count/tổng không đổi; thiếu một, thừa một, scope không được cấp | HOLD quyền và dữ liệu |
| D | Hai payload amount bù nhau | Tập khóa và totals đúng, changed=2 | HOLD payload |
| E | Lặp F03 | Bốn dòng, ba khóa, bản sao dư một | HOLD multiplicity |
| F | Projection quyền có cặp trùng | validateEntity từ chối | HOLD nguồn/projection |
| G | F09 bị gắn token của client 100 | Namespace gốc khác criterion | HOLD mapping |
| H | Identifier có khoảng trắng hoặc approval mất | compile từ chối | HOLD chất lượng quyền |
| I | H2 tại T1 nhưng dùng H1 | Alice còn ba dòng trong ảnh cũ | HOLD freshness của quyền |
| J | Không grant và object đọc thành công theo hợp đồng | Tập rỗng được expected | PASS lọc dòng trong fixture |
| K | Không quan sát được identity hoặc truy vấn lỗi | Không có bằng chứng đọc hợp lệ | UNKNOWN/HOLD, không gọi là J |
| L | Đổi kỳ sang tháng 12 | Expected mới chỉ F13 cho Alice | Ca mới, không trộn kết quả tháng 11 |

Không chạy lần lượt B rồi C trên cùng mảng đã bị sửa. Mỗi ca bắt đầu từ clone baseline. Nếu không làm vậy, không thể biết cổng nào phát hiện lỗi nào, và một lỗi trước có thể khiến assert của lỗi sau đạt vì lý do không liên quan.

### 6.1 Ca từ chối là một phần của nghiệm thu

Khi kiểm quyền, chỉ chứng minh persona được phép thấy dữ liệu là chưa đủ. Cần có trường hợp không grant, scope gần giống nhưng khác namespace và grant đã thu hồi. Một người thấy đúng công ty của mình nhưng vẫn thấy thêm công ty khác chưa được phép không đạt yêu cầu.

Tuy vậy, “thử từ chối” trong bài chỉ là so mảng expected. Nếu kiểm trong môi trường thật, phải dùng danh tính kiểm thử và tập dữ liệu được chủ hệ thống duyệt cho hoạt động đó. Không lấy một tên người thật bất kỳ, không dò tài khoản tồn tại, không mở đường đọc ngoài phạm vi để xem có bị chặn hay không.

### 6.2 Thu hồi phải kiểm tại điểm consumer

Tại T1 đúng 03:00Z, H2 loại P01. Expected mới cho Alice là 0 dòng tháng 11. Bản H1 cũ vẫn có thể cho mô hình cũ trả 3 dòng; phép so signature phát hiện ảnh không đúng, không chứng minh hệ thống thật có lỗi cache.

Trong hồ sơ vận hành, cần ghi nguồn quyền được cập nhật khi nào, permissions entity quan sát được ở mốc nào, DAC/protected object tương ứng phiên bản nào và consumer nào đã đọc lại. Độ trễ chấp nhận cho thu hồi do chủ an toàn và nghiệp vụ chốt, không lấy một con số tự đặt từ bài làm SLA chung.

Nếu chưa có bằng chứng propagation, ghi “chưa chứng nhận thu hồi tại consumer” và nêu owner kiểm lại. Không giữ grant cũ như phương án dự phòng tiện lợi; cũng không tự chỉnh quyền thật trong lúc làm bài.

## 7. Sản phẩm mẫu: hồ sơ DAC từ nguồn quyền đến quyết định

Nhóm báo cáo cần đọc chi tiết tháng 11 từ SYN_FACT_C17 theo chính sách H1 tại T0; nguồn đầu vào có 14 fact và 12 quyết định quyền. Sản phẩm hoàn chỉnh của case là projection tám cặp ở mục 3.4, phiếu DAC/mapping ở mục 4, expected persona ở mục 3.5, ma trận kiểm A–L và phiếu kết luận T0 ở mục 7.3. Tất cả là hiện vật thiết kế và tính toán tổng hợp, chưa tạo object hay đọc tenant.

Chuỗi đầu-cuối là: kiểm hợp đồng nguồn → giải trình P09–P12 không hiệu lực → so tám cặp H1 → nối criterion với namespace fact → kiểm persona dương và no-grant → giữ phản ví dụ mất dòng 0/ngoài scope/payload → ghi PASS chỉ cho fixture và HOLD phát hành. Khi chuyển sang H2 tại T1, tạo hồ sơ riêng và expected Alice rỗng; không thay lịch sử T0 thành kết quả thu hồi. Nếu thiếu approval, identity, ảnh quyền hoặc bằng chứng consumer, dừng ở cổng tương ứng thay vì tự sửa dữ liệu để vượt kiểm.

### 7.1 Sản phẩm cần nộp

Một bộ sản phẩm đủ dùng gồm:

1. Hợp đồng nguồn quyền và manifest H1.
2. Bảng quyết định nguồn 12 dòng, kèm giải trình bốn dòng không thành grant T0.
3. Permissions projection tám cặp exact và phiếu kiểm uniqueness.
4. Phiếu DAC: structure, identifier, criterion, owner và space type.
5. Mapping từ namespace fact đến AUTH_SCOPE, sau đó criterion đến protected output.
6. Expected cho từng persona và ma trận ca âm độc lập.
7. Phiếu kết luận ghi rõ phần chưa kiểm SAP runtime và quyền phát hành.

Không cần đính kèm toàn bộ danh sách người dùng thật để người đọc tin thiết kế. Khi áp dụng thật, chọn bằng chứng tối thiểu, che các phần không cần thiết và kiểm audience của phiếu. Bảng quyền cũng là dữ liệu nhạy cảm về tổ chức, không phải một danh mục mặc nhiên công khai.

### 7.2 Các quyết định thiết kế và lý do

| Quyết định | Lý do trong tình huống | Rủi ro nếu làm khác |
|---|---|---|
| Một criterion scope đầy đủ | Company tái dùng giữa system/client | Cấp rộng sang F08/F09 chỉ vì cùng VN10 |
| Entity chỉ chiếu grant tại mốc đã chốt | Raw có thu hồi, tương lai, hết hạn và pending | P09–P12 thành quyền đang dùng |
| Identifier nguyên dạng theo hợp đồng | Tên hiển thị/canonicalization không được duyệt | Gắn grant vào sai danh tính |
| So exact pairs trước so kết quả fact | Hai persona có thể tình cờ cùng tổng | Entity sai mà một báo cáo chưa lộ lỗi |
| Tách data, policy và runtime | Oracle không có session hay runtime | PASS mô hình bị hiểu thành an toàn sản xuất |
| Giữ H1/H2 riêng | Thu hồi là thay đổi quyền có thời điểm | Ghi đè lịch sử và không tái lập được kết luận |

Nếu sau này công ty được định danh duy nhất trong một domain khác, có thể chọn cách thiết kế khác. Nhưng không được giảm miền bảo vệ chỉ vì dữ liệu mẫu hôm nay chưa có mã trùng. Thay đổi hợp đồng phải có chủ phê duyệt và bộ expected được đánh giá lại.

### 7.3 Phiếu kết luận mẫu T0

```text
Artifact: SYN_DAC02_REVIEW_T0
Evidence type: IN_MEMORY_SYNTHETIC_ONLY
Product: November document detail, period [2026-11-01, 2026-12-01)
Fact snapshot: SYN_FACT_C17
Permission snapshot / evaluation instant: SYN_PERM_H1 / 2026-12-17T02:00:00Z
Permission history: 12 decisions
Effective entity: 8 unique USER_ID + AUTH_SCOPE pairs; exact expected match
Structure: Single Values; identifier USER_ID; criterion AUTH_SCOPE
Mapping contract: system|client|company with validated delimiter-free components
Alice: F01,F02,F03; 3 keys; VND1000000 minor; no USD group
Bob: F04,F05,F10,F11; 4 keys; VND800000 minor; no USD group
Clara: F06,F07,F08,F12; 4 keys; VND700000 / USD12000 minor
Dung: F09; 1 key; VND900000 minor
Lead: F01,F02,F03,F04,F05,F11; 6 keys; VND1550000 minor
No-grant personas: empty result as modeled; not an authentication test
Decision: PASS for fixture policy and row-preservation checks at T0
SAP object creation / deployment / runtime consumer read: NOT_EXECUTED
Release: HOLD until authorized runtime, identity, lineage and consumer evidence exists
Owner to complete: authorized policy owner, model owner and consumer test owner
```

Phiếu không ghi người thật, tenant ID, token, connection string hoặc hồ sơ cấp quyền ngoài yêu cầu. Khi dùng một phiếu thật, vị trí bằng chứng và người chịu trách nhiệm phải là thông tin xác minh được trong phạm vi cho phép, không chép nguyên các vai trò giả từ bài.

### 7.4 Đọc preview với giới hạn đúng

SAP có công cụ View as User để rà soát tác động DAC theo một định danh, nhưng tài liệu giới hạn loại editor, trạng thái deployed và trường hợp nguồn/object chia sẻ giữa các space. Preview còn có giới hạn lượng dòng hiển thị. Vì vậy một preview không phải bằng chứng đủ cho mọi đường tiêu thụ hoặc toàn bộ tập dữ liệu. [SAP: Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md)

Trong bản kế hoạch được duyệt, hãy ghi cả object đang xem, current space, danh tính mô phỏng hay danh tính consumer thật, input/filter, phiên bản và phạm vi được phủ. Nếu chỉ được cung cấp một mẫu, chỉ kết luận cho mẫu đó. Không bịa “0 dòng ngoài quyền” cho toàn sản phẩm chỉ vì 20 dòng đầu đều thuộc VN10.

Với bảng lớn, thiết kế kiểm read-only tại nơi dữ liệu được quản lý: đối chiếu quyền theo scope, count theo phân vùng và các phép kiểm thiếu/thừa khóa. Không cần kéo toàn bộ hồ sơ người dùng hoặc chứng từ về máy để có bằng chứng tốt. Nội dung câu kiểm và phạm vi thực hiện phải được chủ hệ thống cho phép; bài này không chạy những phép đọc đó.

### 7.5 Tiêu chí nghiệm thu của case đầu-cuối

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận đúng phạm vi |
|---|---|---|
| H1 gồm 12 quyết định tại T0, đúng hợp đồng nguồn | Tính grant hiệu lực rồi so hai chiều với tám cặp độc lập | Đúng P01–P08; P09 thu hồi, P10 chưa tới hạn, P11 hết hạn, P12 pending; chỉ PASS projection lab |
| Fact C17 có VN10 ở nhiều namespace | Tạo token cùng encoding và rà mapping output tới criterion | F08/F09 không lọt vào Alice; identifier/criterion đúng nghĩa, không chỉ cùng tên cột |
| Persona Alice cùng H1/T0 và kỳ tháng 11 | So khóa, payload, scope và totals với expected | Đúng F01/F02/F03, ba khóa, VND1000000 minor; dòng F03 bằng 0 vẫn hiện diện |
| Ca C hoặc D độc lập có tổng VND vẫn khớp | So thiếu/thừa khóa, allowlist và payload trên clone baseline | C giữ HOLD quyền/dữ liệu vì thiếu F03 và thừa F14; D giữ HOLD payload vì hai khóa đổi amount |
| H2 thu hồi P01 tại đúng T1 | So bảy cặp mới, expected Alice và manifest quan sát | Alice rỗng trong mô hình H2; H1 cũ không chứng minh thu hồi, runtime chưa quan sát vẫn UNKNOWN/HOLD |
| Mọi assert tổng hợp đạt nhưng chưa có runtime/identity consumer | Rà cổng công bố và quyền chia sẻ chính hồ sơ | PASS fixture H1/T0, không phải PASS SAP; giữ HOLD phát hành, chỉ rõ owner và bằng chứng cần bổ sung |

Các tiêu chí là đầu ra có thể rà soát của bài. Chúng không cho phép người học tạo DAC, thử tài khoản hay phát hành báo cáo thật; các hành động đó cần quy trình và phạm vi được chủ hệ thống duyệt riêng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa trong hồ sơ thiết kế |
|---|---|---|
| Dùng tên hiển thị làm identifier | Nhầm hai người cùng tên hoặc không match ai | Xác nhận identifier chính xác theo đường tiêu thụ |
| Cast `0010` thành số 10 | Mất định danh hoặc match sai | Giữ company dạng chuỗi từ nguồn đến criterion |
| Chỉ map company VN10 | Trộn F01 với F08/F09 | Giữ đủ system/client/company của hợp đồng |
| Chọn raw history làm entity không xử lý hiệu lực | P09–P12 thành grant | Kiểm state/approval/time/revocation tại ảnh đã chốt |
| Nghĩ có cột validTo thì DAC tự xử lý hạn | Grant hết hạn vẫn có thể nằm trong projection | Chỉ rõ lớp nào tính tập effective và cách kiểm lại |
| Đúng tám dòng nhưng sai một cặp | Count quyền đúng, quyền thực sai | So thiếu/thừa pair và nội dung, không chỉ count |
| Dùng tổng tiền để chứng minh không lộ dữ liệu | Dòng ngoài quyền bằng 0 không đổi tổng | So tập khóa, scope và payload cho từng persona |
| Inner join fact với lịch sử nhiều quyền | Có thể nhân fact trong mô hình tự thiết kế | Chốt grain entity, kiểm duplicate và semantics lọc |
| Thử persona không grant nhưng truy vấn bị lỗi rồi ghi PASS | Không biết tầng nào từ chối | Tách kết quả lọc rỗng, xác thực, object permission và lỗi kỹ thuật |
| Copy H1 sang biên bản T1 | Không chứng minh thu hồi | Giữ H2 riêng, đọc lại điểm consumer và mốc quyền |
| Dùng Preview SQL sinh ra làm chuẩn quyền độc lập | Hai phía có thể cùng mapping sai | Expected lấy từ quyết định đã duyệt, kiểm namespace trước |
| Một ảnh Deployed thay toàn bộ nghiệm thu | Đúng định nghĩa chưa chắc đúng dữ liệu/identity | Liên kết policy–definition–runtime–consumer bằng chứng riêng |

## Bài thực hành

Mọi bài dưới đây thực hiện trên giấy hoặc mảng tổng hợp. Không truy cập tenant, không tạo object, không dùng tài khoản thật và không thay quyền. Tự nộp đầu ra trước khi mở gợi ý.

### Bài 1. Chiếu nguồn quyền tại T0

**Đầu vào:** Bảng 12 quyết định H1, hợp đồng khoảng `[from,to)` và T0. Không dùng kết quả `compile` như lời giải sẵn.

**Đầu ra cần nộp:** Tám cặp USER_ID–AUTH_SCOPE; lý do riêng cho P09, P10, P11, P12; một câu giải thích vì sao projection không nên còn status PENDING. Nêu ba cổng kiểm không thể thay bằng count tám dòng.

### Bài 2. Tạo phiếu DAC và bảng mapping

**Đầu vào:** Alice được cấp `S4A/100/VN10`, còn fact có F08 thuộc S4B/100/VN10 và F09 thuộc S4A/200/VN10. Modeler đề xuất chỉ dùng company để đơn giản hóa.

**Đầu ra cần nộp:** Phiếu Structure/Permissions Entity/Identifier Column/criterion; mapping đúng; hai phản ví dụ của đề xuất bỏ namespace; tập Alice kỳ vọng và tổng VND. Không viết rằng object đã được tạo trên SAP.

### Bài 3. Count và tiền đều không thấy lỗi

**Đầu vào:** Kết quả Alice có F01, F02 và một bản F14 nhưng amount của bản F14 bị đổi thành 0. Ca khác độc lập giữ F01/F02/F03 nhưng tăng F01 thêm 100 và giảm F02 thêm 100.

**Đầu ra cần nộp:** Count, tổng VND, số khóa thiếu/thừa và số payload sai của từng ca; xác định cổng nào giữ HOLD. Giải thích vì sao dòng 0 vẫn cần kiểm quyền.

### Bài 4. Thu hồi tại biên thời gian

**Đầu vào:** H2 giống H1 nhưng P01 có revokedAt=T1=`2026-12-17T03:00:00Z`. Tại T1, một hệ thống quan sát trả ba dòng Alice cũ. Chỉ biết đó là output một ảnh lưu lại, chưa có bằng chứng consumer truy vấn thành công tại T1.

**Đầu ra cần nộp:** Số cặp H2, expected Alice, hai giả thuyết cần phân biệt và danh sách bằng chứng bổ sung. Viết kết luận không quy lỗi cache hay runtime khi chưa quan sát, và không tự đổi quyền thật.

### Bài 5. Một tập rỗng có thể có nhiều nghĩa

**Đầu vào:** (a) `none.lab` đọc thành công protected product theo hợp đồng lab; (b) Alice đọc kỳ tháng 10 trên cùng fact; (c) không xác định được identity hoặc truy vấn lỗi; (d) Alice đọc tháng 12.

**Đầu ra cần nộp:** Expected của bốn trường hợp, phân biệt dữ liệu rỗng và thiếu bằng chứng. Với (d), nêu vì sao phải dùng expected riêng thay cho thay đổi lịch sử kết luận tháng 11.

### Bài 6. Viết biên bản bàn giao

**Đầu vào:** Tám cặp H1 đúng; fixture dương/âm đều PASS. Chưa có runtime DAC/protected view; chưa có identity từ consumer; chưa biết object nguồn có được chia sẻ từ space khác hay không.

**Đầu ra cần nộp:** Một phiếu ngắn có scope, manifest, điều đạt, điều chưa đạt, owner, điều kiện kiểm lại và trạng thái công bố. Nêu vì sao “tất cả kiểm thử đều đạt” phải có phần bổ nghĩa về phạm vi.

<details>
<summary>Gợi ý tự đối chiếu sáu bài thực hành</summary>

**Bài 1.** P01–P08 tạo tám cặp ở mục 3.4. P09 đã thu hồi trước T0; P10 tương lai; P11 hết hạn trước T0; P12 pending và chưa approval. Projection cấp DAC chỉ chứa grant đang hiệu lực theo hợp đồng, không cung cấp lịch sử quyết định như quyền hiện tại. Cần kiểm exact pairs, identity/domain và tính hiệu lực/phê duyệt; count tám không chứng minh đúng tám cặp.

**Bài 2.** Single Values, entity V_LAB_PERMISSION_H1, identifier USER_ID, criterion AUTH_SCOPE; map output AUTH_SCOPE tạo từ đủ system/client/company theo encoding đã duyệt. Bỏ system có thể làm Alice nhận F08; bỏ client có thể làm nhận F09. Alice đúng F01/F02/F03, ba khóa, VND1000000 minor. Nếu chỉ lọc company VN10 trên fixture tháng 11, còn F08/F09, thành năm dòng và VND2600000; đó là phản ví dụ của thiết kế lọc sai trong lab, không phải kết quả đã quan sát trên SAP.

**Bài 3.** Ca thay F03: ba dòng, VND1000000, thiếu một khóa F03/thừa một khóa F14; payload sai trên khóa chung bằng 0 theo định nghĩa check, nhưng row ngoài allowlist có mặt. Giữ HOLD quyền và dữ liệu. Ca bù amount: ba dòng, tổng không đổi, thiếu/thừa bằng 0 nhưng changed=2; HOLD payload. Giá trị tiền bằng 0 không làm quyền sở hữu hoặc danh tính chứng từ biến mất.

**Bài 4.** H2 có bảy cặp, Alice không có dòng tại đúng T1 vì revokedAt<=T1. Có thể ảnh output đang dùng H1 hoặc là bằng chứng lưu từ trước T1; chưa biết consumer thật đang dùng gì. Cần manifest ảnh quyền, thời điểm/cấu hình runtime đang đọc, identity/consumer và bằng chứng readback hợp lệ tại mốc đã thống nhất. Kết luận: H1 không đáp ứng expected H2; runtime tại consumer chưa chứng minh, giữ HOLD thu hồi/phát hành theo phạm vi. Không kết luận cụ thể cache lỗi và không thực hiện can thiệp thật.

**Bài 5.** (a) Tập rỗng đúng hợp đồng no-grant trong fixture, không kiểm đăng nhập. (b) Tập rỗng vì không có fact tháng 10, không chứng minh mọi quyền. (c) UNKNOWN/HOLD, không đổi thành PASS rỗng. (d) F13, một dòng VND300000 minor; scope kỳ mới phải có manifest/expected riêng. Không ghi đè kết luận tháng 11 bằng tập tháng 12.

**Bài 6.** Phiếu ghi SYN_FACT_C17/SYN_PERM_H1, T0, tháng 11; entity exact tám cặp và expected persona đạt trong bộ nhớ. DAC/protected runtime, identity, lineage và consumer chưa kiểm; công bố HOLD. Chủ nguồn quyền xác nhận snapshot, chủ model xác minh mapping/runtime và chủ consumer thực hiện readback trong phạm vi được duyệt. Câu đúng là “mọi ca tổng hợp đã nêu đều đạt”; không phải “đã nghiệm thu quyền trên SAP”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nguồn quyền đã được duyệt vẫn chưa chứng minh DAC bảo vệ đúng consumer? Nêu ba lớp bằng chứng phải tách riêng.
2. AUTH_SCOPE là một criterion ghép của lab. Điều gì phải kiểm trước khi áp encoding này cho một object khác hoặc đổi sang nhiều criteria riêng?
3. Có cột validTo và revokedAt trong raw permissions table đã đủ để khẳng định DAC tự xét thời gian chưa? Mốc nào phải đi với expected?
4. Vì sao uniqueness của tám cặp quyền và việc Alice thấy ba dòng đều chưa đủ nếu chưa kiểm namespace và payload?
5. Không có nhóm USD, có dòng USD bằng 0 và truy vấn thất bại có thể cùng được giao diện trình bày gần giống nhau. Hồ sơ kiểm cần giữ khác biệt nào?
6. H1/H2 dùng cùng fact C17. Vì sao không được dùng postingDate tháng 11 để bỏ qua thay đổi quyền ở T1 tháng 12?
7. Một preview đúng và oracle PASS cho phép kết luận gì, và chưa cho phép kết luận gì về phát hành, thu hồi hoặc quyền xuất hồ sơ?

<details>
<summary>Gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Tách nguồn đã duyệt, thiết kế diễn đạt đúng và thực thi trên đường consumer. Grant nguồn đúng không ngăn mapping nhầm, còn mapping đúng trên giấy không xác minh identity hoặc bản runtime đang dùng. Chỉ ghi PASS ở lớp có bằng chứng.

**Câu 2.** Xác minh miền company/namespace, dấu phân cách, kiểu/độ dài, domain và cách tạo giá trị tương đồng hai phía; token lab không phải schema SAP mặc định. Đổi sang nhiều criteria còn phải xác minh ngữ nghĩa tổ hợp và expected cặp được duyệt, không coi các danh sách riêng đương nhiên bảo toàn cặp.

**Câu 3.** Chưa. Trong lab, compile tính projection tại instant theo chính sách [from,to) và revokedAt; các cột raw không tự thành điều kiện lọc DAC. Expected phải gắn snapshot quyền và instant, ngoài fact cut/kỳ báo cáo; thực thi cập nhật theo thời gian còn cần bằng chứng riêng.

**Câu 4.** Tám cặp khác nhau có thể chứa sai scope; ba dòng Alice có thể thay F03 bằng F14 bằng 0 hoặc sai hai amount bù nhau. Phải so exact pairs, khóa hai chiều, multiplicity, scope và payload độc lập. Đúng tổng không bù được cấp sai miền.

**Câu 5.** Giữ số dòng và tập khóa/currency thực sự có mặt cùng trạng thái query. Alice không có USD; Clara có F12 USD bằng 0 cùng F06/F07; lỗi đọc không cung cấp readback hợp lệ. Không biến NULL/không có nhóm hoặc lỗi kỹ thuật thành số 0 đã chứng nhận.

**Câu 6.** PostingDate xác định tập fact của sản phẩm, còn policy instant xác định quyền đọc theo hợp đồng hiện tại. H2 thay quyền dù fact không đổi; tại T1 Alice phải rỗng trong mô hình. Nếu cần chính sách quyền theo ngày chứng từ thì đó là hợp đồng khác, không tự suy thêm.

**Câu 7.** Có thể PASS logic và dữ kiện tổng hợp đã kiểm, hoặc đúng phạm vi preview được phép nếu có bằng chứng thật. Chưa chứng minh mọi consumer, full coverage, propagation thu hồi hay quyền chia sẻ/export. Cổng phát hành vẫn HOLD khi thiếu runtime/identity/audience, không mượn tài khoản rộng hoặc tự đổi quyền để hoàn tất.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng chốt sản phẩm tháng 11, C17, H1/T0 và owner nguồn quyền; mã approval chỉ là nhãn lab, không bị gọi là phê duyệt thật.
- [ ] Phân biệt raw history 12 quyết định với projection tám cặp và kết quả từng persona; không cộng các persona chồng quyền thành tổng nguồn.
- [ ] Identifier theo đúng hợp đồng và đường tiêu thụ, không lấy display name hay tự trim/lower để làm grant match.
- [ ] Company scope giữ system/client/company, mã 0010 và encoding không va chạm; namespace fact được so với AUTH_SCOPE từng dòng.
- [ ] Single Values, Permissions Entity, Identifier Column và criterion được ghi riêng; mọi criterion có mapping đúng vào output.
- [ ] P09–P12 có lý do không hiệu lực tại T0; validTo/revokedAt không bị hiểu là điều kiện SAP tự áp mà chưa có thiết kế chứng minh.
- [ ] H1 exact tám cặp duy nhất; nguồn quyền thiếu/mơ hồ/lỗi giữ HOLD, không mở mặc định hoặc giả thành deny thành công.
- [ ] Expected từng persona cùng snapshot/kỳ được so đủ khóa/payload/multiplicity; giữ F03/F12 bằng 0, số âm và từng currency.
- [ ] Các ca độc lập thiếu F03, thừa F14 bằng 0, payload bù tổng, trùng pair/fact và mapping sai client đều bị bắt bằng cổng thích hợp.
- [ ] H2 có bảy cặp tại đúng T1, Alice rỗng theo mô hình; H1 cũ và ảnh output cũ không bị dùng làm bằng chứng consumer sau thu hồi.
- [ ] Biên bản tách PASS fixture, UNKNOWN runtime/identity và HOLD phát hành; preview/top-N không bị gọi coverage toàn sản phẩm.
- [ ] Hồ sơ chỉ chứa bằng chứng đúng audience, không có dữ liệu thật/secret hoặc thao tác quyền, deploy, kết nối, thử tài khoản hay tuyên bố đã chạy SAP.

## 8. Từ bản thiết kế sang bằng chứng vận hành

Trước khi đưa bản thiết kế vào một quy trình triển khai được cấp quyền, chủ công việc cần xác định những điểm chưa được lab xử lý: nguồn quyền thay đổi thế nào, projection có cập nhật đúng thời gian không, consumer có giữ kết quả cũ không, báo cáo có dùng protected path đúng không và ai có thể sửa nguồn/mapping. Những điểm đó không được chữa bằng thêm một nhãn “an toàn” vào tài liệu.

Một thay đổi của bảng quyền có thể không đổi schema DAC nhưng đổi tập dữ liệu người dùng được đọc. Vì vậy lịch sử quyết định và ảnh dữ liệu quyền quan trọng không kém phiên bản object. Cần giữ được câu trả lời “tại thời điểm kiểm, dùng những cặp nào và vì sao”, không chỉ tên object đã tồn tại từ tháng trước.

Khi có nhiều sản phẩm dùng một nguồn quyền, mỗi sản phẩm vẫn cần kiểm miền criterion tương thích. Một token cho product tài chính không tự được dùng cho bảng nhân sự hoặc một chỉ tiêu đã tổng hợp xuyên company. Nếu output mất chiều công ty trước khi bảo vệ, không thể lấy một company đại diện cho cả nhóm rồi gọi là đúng quyền. Phải xem lại grain, vị trí bảo vệ và thiết kế sản phẩm với chủ có trách nhiệm.

Tương tự, một quyền xem dữ liệu không mặc nhiên bao gồm quyền xuất file hoặc chia sẻ kết quả cho người khác. Hồ sơ bàn giao phải nêu audience được phép của chính bằng chứng. Trong bài, mọi persona và số liệu là tổng hợp, nhưng nguyên tắc tối thiểu hóa vẫn nên được thực hành để không tạo thói quen đưa toàn bộ permission history vào một báo cáo công khai.

Điểm kết thúc đúng của bài là một thiết kế đọc được và một bộ expected có thể kiểm lại: nguồn 12 quyết định, projection tám cặp tại T0, kết quả riêng từng persona, mapping đủ namespace và các ca bắt sai mà count/tổng bỏ lọt. Điểm kết thúc đó chưa phải lệnh triển khai, chưa phải chứng nhận quyền trên tenant và chưa chuyển trách nhiệm phê duyệt từ chủ dữ liệu sang người viết oracle.

## Tài liệu tham khảo

Các nguồn SAP chính thức dưới đây được đối chiếu ngày **17/12/2026**. Tên object lab, các cặp quyền, công thức thời gian, fixture và ngưỡng nghiệm thu là thiết kế học tập, không phải dữ liệu/quy trình mặc định SAP. Khi áp dụng thực tế, kiểm tài liệu đúng release, storage type, đường identity và phạm vi quyền được giao.

1. [Create a Single Values Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md): permissions entity, identifier và single-value criteria.
2. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): ranh giới bảo vệ, loại space, kiến trúc entity và chia sẻ giữa các space.
3. [Apply a Data Access Control to a Graphical or SQL View](https://raw.githubusercontent.com/SAP-docs/sap-datasphere/main/docs/Acquiring-Preparing-Modeling-Data/apply-a-data-access-control-to-a-graphical-or-sql-view-8f79fc8.md): gắn DAC vào output và map từng criterion.
4. [Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md): phân biệt privilege, permission và scope.
5. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): định nghĩa design-time và runtime.
6. [Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md): preview, View as User và giới hạn đối với DAC/nguồn chia sẻ.
