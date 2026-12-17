# Thiết kế bảng quyền theo người dùng và công ty

> **Trọng tâm bài học:** Bảng quyền phải xác định đúng người, đúng bộ công ty và đúng phiên bản chính sách tại thời điểm đọc; mã công ty giống nhau hoặc báo cáo có số không chứng minh quyền đã đúng. **Nguyên tắc cốt lõi:** Chốt allowlist từ quyết định được duyệt, không suy quyền từ sự vắng mặt hoặc dữ liệu đoán, rồi đối chiếu từng khóa/payload và giữ riêng cổng thực thi ở consumer.

## Mục tiêu học tập

- Thiết kế khóa danh tính và company scope đủ namespace, phân biệt grain hồ sơ quyết định với projection đang hiệu lực.
- Tính allowlist theo trạng thái, registry, khoảng hiệu lực và thu hồi tại các instant đã chốt.
- Kiểm chứng tập fact được phép bằng expected độc lập, bao gồm dòng 0, số âm và tổng riêng currency.
- Phát hiện quyền chéo, hồ sơ trùng, policy cũ và lỗi payload dù count hoặc tổng tiền có vẻ đúng.
- Phân biệt policy rỗng hợp lệ, lỗi tính projection và lỗi đọc; không biến lỗi thành bằng chứng deny thành công.
- Lập hồ sơ PASS/HOLD/UNKNOWN với owner, audience và bằng chứng còn thiếu cho DAC và consumer.

Một người được đọc báo cáo của VN10 không vì thế được đọc mọi bản ghi có mã công ty `VN10` trong tất cả hệ thống. Một người đã chuyển nhiệm vụ cũng không được giữ quyền chỉ vì bảng phân quyền chưa làm mới. Thiết kế bảng quyền vì vậy phải giải quyết đồng thời **danh tính, miền công ty, hiệu lực và bằng chứng áp dụng**, trước khi xét giao diện tạo Data Access Control.

Bài thuộc chương **Quyền và tác vụ Datasphere**, module **SAP_DATA_ANALYTICS**. Mục đích là bảo vệ đường đọc báo cáo và sản phẩm dữ liệu từ chứng từ SAP; bảng quyền phải gắn được với khóa công ty trong fact đã đối soát. Bài không dạy quản trị danh tính tổng quát hoặc hướng dẫn mở quyền trên tenant.

**Ranh giới thực hành:** Tất cả persona, tên object, yêu cầu duyệt, ngày và chứng từ dưới đây đều tổng hợp. Mã JavaScript chỉ dùng mảng, Set và Map trong bộ nhớ. Không kết nối SAP, không đọc tài khoản thật, không gửi yêu cầu cấp quyền, không thu thập token, không giả mạo phiên người khác, không triển khai DAC và không thay đổi quyền. Khi nói đến kiểm chứng runtime, bài chỉ mô tả loại bằng chứng người có trách nhiệm cần thu thập trong một đợt kiểm thử đã được phê duyệt.

## 1. Tách bốn câu hỏi trước khi thiết kế bảng

| Câu hỏi | Sản phẩm cần có | Không được dùng thay thế |
|---|---|---|
| Người dùng có được mở công cụ/object không? | Vai trò và quyền thao tác được tổ chức phê duyệt | Một dòng trong bảng user–company |
| Người dùng được đọc những công ty nào? | Allowlist đúng danh tính và namespace công ty | Chức danh, tên hiển thị hoặc bộ lọc báo cáo |
| Quyền đó có hiệu lực tại thời điểm đang xét không? | Chính sách hiệu lực, thu hồi và phiên bản quyền | Ngày phát sinh chứng từ hoặc thời điểm refresh màn hình |
| Đường đọc cụ thể có thực thi đúng chính sách không? | Readback gắn consumer, danh tính và phiên bản có hiệu lực | Kết quả oracle hoặc bản thiết kế đã lưu |

SAP phân biệt privilege với mức permission và phân biệt phạm vi toàn tenant với phạm vi space. Vì vậy thiết kế row-level không tự cấp quyền vào ứng dụng hoặc thay vai trò quản trị. [SAP: Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md)

Theo tài liệu SAP, permissions entity có thể là bảng hoặc view chứa định danh và tiêu chí để DAC dùng. Bài chọn phương án **Single Values**, tức một danh tính có thể có nhiều giá trị được phép; người không có ID tương ứng không thấy dòng trong protected view. Định dạng ID phải theo nhà cung cấp danh tính, không mặc định là email. [SAP: Create a Single Values Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md)

Bốn câu hỏi có thể cho bốn kết luận khác nhau. Ví dụ oracle cho biết U_NEW không có công ty nào: đó là kết luận của chính sách tổng hợp, không phải bằng chứng người đó đã đăng nhập thất bại. Ngược lại, mở được model không chứng minh nhìn thấy đúng tập công ty.

### 1.1 Phạm vi kỹ thuật của bài

Hợp đồng minh họa hướng tới **standard space dùng SAP HANA**, không phải file space. Tài liệu SAP nêu DAC không được hỗ trợ cho file space. Tài liệu cũng cảnh báo không xem môi trường modeler trong space sở hữu như một ranh giới bảo vệ tuyệt đối; phải thiết kế đường tiêu thụ được kiểm soát và tách nhiệm vụ phù hợp. Đây là giới hạn để phân tích rủi ro, không phải bài tập tìm cách vượt quyền. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md)

Trong bài, chỉ kết luận trên hợp đồng `LAB_USER_COMPANY_01`. Các cột `validFrom`, `validTo`, `revokedAt`, `approvalRef` và trạng thái hồ sơ là thiết kế quản trị của lab. Không được viết rằng chỉ cần thêm những cột này vào permissions entity thì SAP tự hiểu chúng thành điều kiện hết hạn/thu hồi.

### 1.2 Tập được phép đọc khác bộ lọc người xem chọn

Gọi F là tập fact thuộc sản phẩm. Gọi A(u,t,p) là tập công ty được phép của persona u tại instant t, theo policy snapshot p. Với bộ lọc báo cáo B do người xem chọn, kết quả hợp đồng là:

**Kết quả = fact thuộc F và công ty nằm trong A(u,t,p) và thỏa B.**

Bộ lọc B chỉ được thu hẹp tập đã cho phép. Bỏ filter trong giao diện không được làm tập lớn hơn A. Trường hợp người dùng chọn một công ty chưa được phép phải trả kết quả theo hợp đồng của đường đọc, không tự thêm quyền để làm báo cáo có số.

Quyền ở bài này áp dụng khi đọc, không theo posting date. Thu hồi quyền hôm nay có nghĩa không còn đọc dữ liệu cũ của công ty đó qua đường hiện tại, trừ khi có một chính sách lịch sử riêng được phê duyệt. Đó là lựa chọn nghiệp vụ của lab, không phải quy tắc phổ quát cho mọi hệ thống.


### 1.3 Chuỗi bằng chứng trước khi công bố quyền

Sơ đồ mô tả cổng kiểm trên hồ sơ tổng hợp, không phát lệnh vào SAP. Nhánh kết quả rỗng chỉ hợp lệ sau khi policy và phép đọc đều có ngữ cảnh đủ; lỗi ở một cổng phải giữ được nguyên nhân thay vì bị đổi nhãn thành quyền rỗng.

```mermaid
flowchart TD
    A["Chốt persona company scope và đường consumer"] --> B["Liên kết quyết định duyệt registry và policy snapshot"]
    B --> C{"Schema identity và scope hợp lệ?"}
    C -- Chưa --> H["HOLD candidate và giao owner xác minh"]
    C -- Có --> D["Tính hiệu lực tại instant đã chốt"]
    D --> E{"Active scope có trùng hoặc mơ hồ?"}
    E -- Có --> H
    E -- Không --> F["Lập projection và expected độc lập"]
    F --> G["Đọc fact trong bộ nhớ theo membership"]
    G --> I{"Khóa payload và từng currency khớp?"}
    I -- Không --> J["HOLD readback và giữ sai khác"]
    I -- Có --> K["PASS riêng hợp đồng fixture"]
    K --> L["Kiểm identity runtime và lan truyền thu hồi riêng"]
    L --> M["Chưa đủ bằng chứng thì giữ HOLD vận hành"]
    H --> M
    J --> M
```

## 2. Hợp đồng danh tính và khóa công ty

### 2.1 Không dùng tên hiển thị như một khóa

Registry tổng hợp có năm persona. `principalId` là chuỗi bất biến trong fixture, không phải tài khoản thật; mỗi chuỗi được so chính xác, có phân biệt hoa/thường và khoảng trắng. Đây là quy ước lab để nhìn rõ lỗi mapping. Khi áp dụng thật phải xác nhận định dạng và so sánh theo cấu hình danh tính thực tế, không suy từ quy ước này.

| principalId | Nhãn giúp đọc tình huống | active trong registry C17 | Vai trò nghiệp vụ giả định |
|---|---|---:|---|
| U_VN | Chuyên viên công ty VN10 | true | Chỉ đọc công ty được duyệt |
| U_MULTI | Chuyên viên hai công ty | true | Đối chiếu VN10 và VN20 |
| U_TEMP | Phụ trách luân chuyển | true | Chuyển phạm vi tại 10:00Z |
| U_NEW | Người mới chờ duyệt | true | Chưa có quyền đã duyệt |
| U_DISABLED | Persona dừng sử dụng | false | Không được đọc trong hợp đồng |

Một nhãn như “Chuyên viên hai công ty” chỉ giải thích bài tập, không tham gia predicate. U_UNKNOWN không nằm trong registry. Chuỗi `u_vn` hoặc `U_VN ` cũng không tự trở thành U_VN.

Nếu một tổ chức đổi email hoặc tên đăng nhập, không suy rằng quyền cũ được phép chuyển tự động. Cần mapping danh tính đã được xác nhận, ngày hiệu lực, phạm vi ảnh hưởng và readback sau thay đổi. Bảng quyền không phải nơi lưu mật khẩu hoặc token.

SAP có phương án dùng custom application attributes của IdP làm identifier; việc đó cần cơ chế identifier type và cấu hình tương ứng. Bài **không dùng** phương án thuộc tính/nhóm đó và không lấy nhãn phòng ban làm danh tính thay thế. [SAP: Use Identity Provider Attributes as Identifiers in Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/use-identity-provider-attributes-as-identifiers-in-data-access-controls-40f493f.md)

### 2.2 Công ty là một bộ khóa có namespace

Trong fixture, company scope là bộ ba có thứ tự **(system, client, company)**. Năm bộ hợp lệ là:

| Mã đọc ngắn trong bài | system | client | company | Ý nghĩa |
|---|---|---|---|---|
| A100_VN10 | S4A | 100 | VN10 | Công ty VN10 trong S4A/client 100 |
| A100_VN20 | S4A | 100 | VN20 | Công ty VN20 trong cùng namespace |
| A100_0010 | S4A | 100 | 0010 | Công ty có số 0 đầu |
| B100_VN10 | S4B | 100 | VN10 | Cùng mã VN10, hệ thống khác |
| A200_VN10 | S4A | 200 | VN10 | Cùng mã VN10, client khác |

Không cast `0010` thành số 10. Không ghép quyền của A100_VN10 vào B100_VN10 hoặc A200_VN10 chỉ vì company giống nhau. Nếu tổ chức có một company identifier chuẩn hóa toàn cục, mapping sang identifier đó cũng cần phiên bản, uniqueness và phê duyệt; bài không tự coi các bản ghi trên là cùng một pháp nhân.

Khóa scope khác khóa fact. Fact cần bảy thành phần: system, client, ledger, company, fiscalYear, document, item. Bảng quyền không cần lặp toàn bộ khóa fact khi chính sách chỉ cấp theo company, nhưng fact phải giữ đủ ba cột cần đối chiếu scope.

### 2.3 Một dòng cấp quyền phải có grain rõ

**Grain hồ sơ:** Một quyết định quyền có mã `grantId`, cho một persona, một company scope, một khoảng hiệu lực và bằng chứng duyệt cụ thể, tại một policy snapshot.

**Grain projection phục vụ predicate:** Một bộ persona–system–client–company đang đủ điều kiện tại instant xét.

Hai grain này không đồng nhất. Hai hồ sơ lịch sử nối tiếp nhau có thể hợp lệ. Hai hồ sơ đang cùng hiệu lực cho cùng bộ scope cần được nhận diện là trùng quyết định, không được nhân chứng từ khi ghép. Lab chặn candidate bị trùng active scope để người có trách nhiệm giải quyết, thay vì âm thầm bỏ hồ sơ thừa.

| Cột của hồ sơ lab | Ràng buộc | Vì sao cần |
|---|---|---|
| grantId | Chuỗi không rỗng, duy nhất trong snapshot | Truy vết quyết định, không phải business key của fact |
| principalId | Phải có trong registry | Không cấp quyền cho nhãn chưa xác minh |
| system/client/company | Bộ scope phải có trong domain | Tránh quyền sai namespace hoặc giá trị tự do |
| state | APPROVED/PENDING/REJECTED/CANCELLED | Không coi mọi hồ sơ là một lần cấp quyền |
| validFrom/validTo | Instant UTC rõ offset, from < to | Không dùng thời gian mơ hồ hoặc khoảng đảo |
| revokedAt | NULL hoặc instant UTC | Chặn quyền từ mốc thu hồi theo hợp đồng |
| approvalRef | Bắt buộc nếu APPROVED | Hồ sơ có trạng thái xanh vẫn cần liên kết phê duyệt |

Không dùng ký tự `*` hoặc company rỗng với nghĩa “tất cả” trong lab. Không có dòng quyền cũng không phải toàn quyền. Chính sách đọc toàn bộ, nếu thật sự cần, phải là một yêu cầu khác với phạm vi và phê duyệt riêng; không được ngầm tạo qua giá trị đặc biệt.

## 3. Dữ liệu chứng từ và đường cơ sở độc lập

### 3.1 Fact snapshot C17

Tất cả dòng dưới có ledger=`0L`, fiscalYear=`2026`, item=`001`, trừ F02 có item=`002`. `document` là chuỗi đúng như bảng; `signedMinor` là số nguyên theo đơn vị nhỏ nhất quy định trong fixture: VND có scale 0, USD có scale 2. Không cộng hai currency với nhau.

| Nhãn | system | client | company | document | signedMinor | currency |
|---|---|---|---|---|---:|---|
| F01 | S4A | 100 | VN10 | D001 | 1200000 | VND |
| F02 | S4A | 100 | VN10 | D001 | -200000 | VND |
| F03 | S4A | 100 | VN10 | D002 | 0 | VND |
| F04 | S4A | 100 | VN20 | D003 | 500000 | VND |
| F05 | S4A | 100 | VN20 | D004 | -50000 | VND |
| F06 | S4A | 100 | 0010 | D005 | 12345 | USD |
| F07 | S4A | 100 | 0010 | D006 | -345 | USD |
| F08 | S4B | 100 | VN10 | D007 | 700000 | VND |
| F09 | S4A | 200 | VN10 | D008 | 900000 | VND |
| F10 | S4A | 100 | VN10 | D009 | 2000 | USD |
| F11 | S4A | 100 | VN20 | D010 | 1000 | USD |
| F12 | S4A | 100 | 0010 | D011 | 0 | USD |

F01/F02 là hai item hợp lệ của cùng một document. F03/F12 bằng 0 vẫn là dòng chứng từ. F08/F09 là chứng từ hợp lệ của namespace khác, không phải bản trùng của F01.

### 3.2 Tính trước tổng theo scope, chưa nhìn mã

| Company scope | Nhãn fact | Số dòng/khóa | VND minor | USD minor |
|---|---|---:|---:|---:|
| A100_VN10 | F01,F02,F03,F10 | 4 | 1000000 | 2000 |
| A100_VN20 | F04,F05,F11 | 3 | 450000 | 1000 |
| A100_0010 | F06,F07,F12 | 3 | Không có nhóm | 12000 |
| B100_VN10 | F08 | 1 | 700000 | Không có nhóm |
| A200_VN10 | F09 | 1 | 900000 | Không có nhóm |
| Toàn fixture | F01–F12 | 12 | 3050000 | 15000 |

Ví dụ A100_VN10 có 1200000 − 200000 + 0 = 1000000 VND; 2000 minor USD = 20.00 USD. A100_0010 có 12345 − 345 + 0 = 12000 minor USD = 120.00 USD. Nhóm không có dòng khác nhóm có một dòng giá trị 0, dù một số biểu diễn tổng cuối đều trông như 0.

Đường cơ sở toàn fixture chỉ dành cho kiểm toán tổng hợp của lab. Không được gửi bảng toàn bộ này cho một persona chỉ được đọc một scope trong hệ thống thật.

## 4. Hồ sơ quyền P0 và thời gian hiệu lực

### 4.1 Mười hai hồ sơ tổng hợp

Nếu không ghi ngoại lệ trong bảng, `validFrom=2026-12-01T00:00:00Z`, `validTo=2027-01-01T00:00:00Z`, `revokedAt=NULL`. Hồ sơ APPROVED có approvalRef=`AP_` nối grantId; các trạng thái khác không có approvalRef. Những mã này là bằng chứng giả định của tình huống, không phải phê duyệt thật.

| grantId | principalId | Company scope | state | Ngoại lệ thời gian |
|---|---|---|---|---|
| G01 | U_VN | A100_VN10 | APPROVED | Không |
| G02 | U_MULTI | A100_VN10 | APPROVED | Không |
| G03 | U_MULTI | A100_VN20 | APPROVED | Không |
| G04 | U_TEMP | A100_0010 | APPROVED | validTo=2026-12-17T10:00:00Z |
| G05 | U_VN | A100_VN20 | APPROVED | revokedAt=2026-12-16T10:00:00Z |
| G06 | U_NEW | A100_VN20 | PENDING | Không |
| G07 | U_DISABLED | A100_VN10 | APPROVED | Không; registry inactive |
| G08 | U_VN | B100_VN10 | APPROVED | validFrom=2026-12-18T00:00:00Z |
| G09 | U_MULTI | A100_0010 | APPROVED | validTo=2026-12-16T00:00:00Z |
| G10 | U_VN | A200_VN10 | REJECTED | Không |
| G11 | U_TEMP | A100_VN20 | APPROVED | validFrom=2026-12-17T10:00:00Z |
| G12 | U_NEW | A100_0010 | CANCELLED | Không |

Số hồ sơ APPROVED không phải số scope đang được phép. Registry inactive, tương lai, hết hạn và thu hồi là các điều kiện riêng. Không đổi G06 thành APPROVED chỉ để U_NEW có dữ liệu cho bài kiểm.

### 4.2 Predicate hiệu lực của hợp đồng lab

Một hồ sơ đóng góp vào allowlist khi và chỉ khi:

1. Snapshot chính sách đã xác định, dữ liệu hồ sơ vượt qua kiểm tra cấu trúc.
2. principalId có trong registry và active=true.
3. state=APPROVED, có approvalRef.
4. validFrom ≤ t < validTo.
5. revokedAt là NULL hoặc t < revokedAt.
6. Scope đầy đủ và không có trùng active scope cho cùng persona.

Khoảng hiệu lực dùng **[from,to)**. Đúng 10:00Z, G04 hết hiệu lực và G11 bắt đầu; không có phút “vừa được cả hai công ty” do diễn giải hai đầu cùng đóng. Đây là quy ước lab. SAP DAC không tự nhận predicate thời gian này từ tên cột.

Tại t, phạm vi là hợp của các bộ scope đủ điều kiện của đúng persona, không phải tích Descartes của từng danh sách system/client/company. Việc dùng bộ tuple trong oracle là đặc tả lab, không phải bằng chứng mọi cách cấu hình nhiều criteria trên tenant đều đã cho đúng kết quả. Thiết kế thật cần thử các cặp chéo không được phê duyệt.

### 4.3 Các mốc kiểm độc lập

- T0=`2026-12-17T09:00:00Z`, tương ứng 16:00 UTC+07:00.
- T1=`2026-12-17T10:00:00Z`, tương ứng 17:00 UTC+07:00.
- T2=`2026-12-17T09:45:00Z`, dùng để so P0 và snapshot sửa P1.
- P1 giống P0 ngoại trừ G03 có revokedAt=`2026-12-17T09:30:00Z`.

P0/P1 là hai snapshot quyền khác nhau; C17 là cùng một snapshot fact. P1 không sửa phép tính đã lưu tại T0/P0. Ngược lại, lấy P0 phục vụ yêu cầu hiện tại T2 khi chính sách đúng là P1 sẽ tạo quyền cũ. Một bản chính sách còn mới theo timestamp không đồng nghĩa nội dung thu hồi đã có trong nó.

### 4.4 Expected phải viết độc lập

| Ca | Snapshot/instant | Persona | Expected fact | Dòng/khóa | VND minor | USD minor |
|---|---|---|---|---:|---:|---:|
| A | P0/T0 | U_VN | F01,F02,F03,F10 | 4 | 1000000 | 2000 |
| B | P0/T0 | U_MULTI | F01,F02,F03,F04,F05,F10,F11 | 7 | 1450000 | 3000 |
| C | P0/T0 | U_TEMP | F06,F07,F12 | 3 | Không có nhóm | 12000 |
| D | P0/T0 | U_NEW | Rỗng | 0 | Không có nhóm | Không có nhóm |
| E | P0/T0 | U_DISABLED | Rỗng | 0 | Không có nhóm | Không có nhóm |
| F | P0/T0 | U_UNKNOWN | Rỗng | 0 | Không có nhóm | Không có nhóm |
| G | P0/T1 | U_TEMP | F04,F05,F11 | 3 | 450000 | 1000 |
| H | P1/T2 | U_MULTI | F01,F02,F03,F10 | 4 | 1000000 | 2000 |

Ca G không cộng thêm C: đó là cùng persona tại thời điểm khác. Ca H không gộp với B: P1 có quyết định thu hồi mới. Các tổng chỉ là chỉ báo bổ sung; tập khóa và payload vẫn là điều kiện chính.

## 5. Oracle tự chứa: kiểm chính sách và tập fact trong bộ nhớ

Mã sau không gọi API và không ghi file. Các hàm `compile`, `read` và `compare` là đặc tả tham chiếu của lab, **không phải cách triển khai thay SAP DAC**. Tham số persona do bài kiểm truyền vào không chứng minh cách tenant xác thực current user. Không thay identifier phiên đăng nhập thật bằng dữ liệu tùy ý từ màn hình lọc.

`compile` dừng nếu candidate policy không hợp lệ. Dừng ở đây có nghĩa **không thể chứng nhận candidate**, không phải tự động triển khai deny-all, giữ quyền cũ hoặc xác nhận tenant đã fail closed. Khi có yêu cầu thu hồi, không được khôi phục policy cũ rộng hơn để làm hệ thống có số; phải theo quy trình an toàn và chủ thể có trách nhiệm.

```javascript
// LAB_USER_COMPANY_01: synthetic, in-memory, no SAP/runtime/I/O.
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const assert = (ok,label) => { if (!ok) throw Error(label); };
const tuple = (...xs) => JSON.stringify(xs);
const copy = x => JSON.parse(JSON.stringify(x));
const domain = [
  ['S4A','100','VN10'], ['S4A','100','VN20'], ['S4A','100','0010'],
  ['S4B','100','VN10'], ['S4A','200','VN10']
];
const scopeSet = new Set(domain.map(x=>tuple(...x)));
const registry = new Map([
  ['U_VN',true], ['U_MULTI',true], ['U_TEMP',true],
  ['U_NEW',true], ['U_DISABLED',false]
]);
const raw = [
  ['F01','S4A','100','VN10','D001','001',1200000,'VND'],
  ['F02','S4A','100','VN10','D001','002',-200000,'VND'],
  ['F03','S4A','100','VN10','D002','001',0,'VND'],
  ['F04','S4A','100','VN20','D003','001',500000,'VND'],
  ['F05','S4A','100','VN20','D004','001',-50000,'VND'],
  ['F06','S4A','100','0010','D005','001',12345,'USD'],
  ['F07','S4A','100','0010','D006','001',-345,'USD'],
  ['F08','S4B','100','VN10','D007','001',700000,'VND'],
  ['F09','S4A','200','VN10','D008','001',900000,'VND'],
  ['F10','S4A','100','VN10','D009','001',2000,'USD'],
  ['F11','S4A','100','VN20','D010','001',1000,'USD'],
  ['F12','S4A','100','0010','D011','001',0,'USD']
];
const facts = raw.map(([id,system,client,company,document,item,signedMinor,currency])=>
  ({id,system,client,company,ledger:'0L',fiscalYear:'2026',document,item,signedMinor,currency}));
const key = f => tuple(f.system,f.client,f.ledger,f.company,f.fiscalYear,f.document,f.item);
const scope = x => tuple(x.system,x.client,x.company);
const payload = f => tuple(f.signedMinor,f.currency);
const nonempty = x => typeof x==='string' && x.length>0 && x.trim()===x;
const instant = s => {
  if (typeof s!=='string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(s))
    throw Error('BAD_INSTANT');
  const ms = Date.parse(s);
  if (!Number.isFinite(ms) || new Date(ms).toISOString().replace('.000Z','Z')!==s)
    throw Error('BAD_INSTANT');
  return ms;
};
function checkFacts(rows) {
  const seen=new Set();
  for (const f of rows) {
    const cols=[f.system,f.client,f.ledger,f.company,f.fiscalYear,f.document,f.item];
    if (!cols.every(nonempty) || !scopeSet.has(scope(f))) throw Error('FACT_KEY_SCOPE');
    if (!['VND','USD'].includes(f.currency) || !Number.isSafeInteger(f.signedMinor))
      throw Error('FACT_AMOUNT_CURRENCY');
    if (seen.has(key(f))) throw Error('FACT_DUPLICATE');
    seen.add(key(f));
  }
}
const baseFrom='2026-12-01T00:00:00Z', baseTo='2027-01-01T00:00:00Z';
const grant=(grantId,principalId,n,state='APPROVED',extra={})=>({
  grantId,principalId,system:domain[n][0],client:domain[n][1],company:domain[n][2],
  state,validFrom:baseFrom,validTo:baseTo,revokedAt:null,
  approvalRef:state==='APPROVED'?'AP_'+grantId:null,...extra
});
const P0=[
  grant('G01','U_VN',0), grant('G02','U_MULTI',0), grant('G03','U_MULTI',1),
  grant('G04','U_TEMP',2,'APPROVED',{validTo:'2026-12-17T10:00:00Z'}),
  grant('G05','U_VN',1,'APPROVED',{revokedAt:'2026-12-16T10:00:00Z'}),
  grant('G06','U_NEW',1,'PENDING'), grant('G07','U_DISABLED',0),
  grant('G08','U_VN',3,'APPROVED',{validFrom:'2026-12-18T00:00:00Z'}),
  grant('G09','U_MULTI',2,'APPROVED',{validTo:'2026-12-16T00:00:00Z'}),
  grant('G10','U_VN',4,'REJECTED'),
  grant('G11','U_TEMP',1,'APPROVED',{validFrom:'2026-12-17T10:00:00Z'}),
  grant('G12','U_NEW',2,'CANCELLED')
];
const P1=P0.map(g=>g.grantId==='G03'?{...g,revokedAt:'2026-12-17T09:30:00Z'}:{...g});
const T0='2026-12-17T09:00:00Z', T1='2026-12-17T10:00:00Z', T2='2026-12-17T09:45:00Z';
function compile(policy,t) {
  const now=instant(t), ids=new Set(), activeScopes=new Set(), out=[];
  for (const g of policy) {
    if (!nonempty(g.grantId) || ids.has(g.grantId)) throw Error('GRANT_ID');
    ids.add(g.grantId);
    if (!nonempty(g.principalId) || !registry.has(g.principalId)) throw Error('PRINCIPAL');
    if (![g.system,g.client,g.company].every(nonempty) || !scopeSet.has(scope(g)))
      throw Error('GRANT_SCOPE');
    if (!['APPROVED','PENDING','REJECTED','CANCELLED'].includes(g.state)) throw Error('STATE');
    const from=instant(g.validFrom), to=instant(g.validTo);
    const rev=g.revokedAt===null?null:instant(g.revokedAt);
    if (from>=to) throw Error('INTERVAL');
    if (g.state==='APPROVED' && !nonempty(g.approvalRef)) throw Error('APPROVAL');
    const eligible=registry.get(g.principalId)===true && g.state==='APPROVED' &&
      from<=now && now<to && (rev===null || now<rev);
    if (!eligible) continue;
    const k=tuple(g.principalId,g.system,g.client,g.company);
    if (activeScopes.has(k)) throw Error('OVERLAPPING_ACTIVE_GRANT');
    activeScopes.add(k);
    out.push({principalId:g.principalId,system:g.system,client:g.client,company:g.company});
  }
  return out;
}
function read(rows,compiled,principalId) {
  checkFacts(rows);
  if (registry.get(principalId)!==true) return [];
  const allow=new Set(compiled.filter(g=>g.principalId===principalId).map(scope));
  // Membership test, not a fan-out join. It never creates a second copy of a fact.
  return rows.filter(f=>allow.has(scope(f)));
}
const labels=rows=>rows.map(f=>f.id).sort();
function totals(rows) {
  const t={};
  for (const f of rows) {
    const next=(t[f.currency]??0)+f.signedMinor;
    if (!Number.isSafeInteger(next)) throw Error('TOTAL_OVERFLOW');
    t[f.currency]=next;
  }
  return Object.fromEntries(Object.entries(t).sort(([a],[b])=>a.localeCompare(b)));
}
function compare(actual,expected) {
  checkFacts(actual); checkFacts(expected);
  const a=new Map(actual.map(f=>[key(f),f])), e=new Map(expected.map(f=>[key(f),f]));
  return {
    missing:[...e.keys()].filter(k=>!a.has(k)).length,
    extra:[...a.keys()].filter(k=>!e.has(k)).length,
    changed:[...e.keys()].filter(k=>a.has(k)&&payload(a.get(k))!==payload(e.get(k))).length
  };
}
const expectedIds={
  A:['F01','F02','F03','F10'],
  B:['F01','F02','F03','F04','F05','F10','F11'],
  C:['F06','F07','F12'], D:[], E:[], F:[],
  G:['F04','F05','F11'], H:['F01','F02','F03','F10']
};
const expectedTotals={
  A:{USD:2000,VND:1000000}, B:{USD:3000,VND:1450000}, C:{USD:12000},
  D:{},E:{},F:{}, G:{USD:1000,VND:450000}, H:{USD:2000,VND:1000000}
};
const fixed=id=>expectedIds[id].map(label=>{
  const row=facts.find(f=>f.id===label); assert(row!==undefined,'EXPECTED_LABEL'); return {...row};
});
const compiled0=compile(P0,T0);
assert(compiled0.length===4,'ACTIVE_GRANTS_T0');
assert(same(totals(facts),{USD:15000,VND:3050000}),'ALL_TOTALS');
const cases=[
  ['A',P0,T0,'U_VN'],['B',P0,T0,'U_MULTI'],['C',P0,T0,'U_TEMP'],
  ['D',P0,T0,'U_NEW'],['E',P0,T0,'U_DISABLED'],['F',P0,T0,'U_UNKNOWN'],
  ['G',P0,T1,'U_TEMP'],['H',P1,T2,'U_MULTI']
];
for (const [id,p,t,u] of cases) {
  const out=read(facts,compile(p,t),u);
  assert(same(labels(out),[...expectedIds[id]].sort()),id+'_KEYS');
  assert(same(totals(out),expectedTotals[id]),id+'_TOTALS');
  assert(same(compare(out,fixed(id)),{missing:0,extra:0,changed:0}),id+'_PAYLOAD');
  console.log(id,out.length,JSON.stringify(totals(out)));
}
function mustThrow(fn,label) { let threw=false; try{fn();}catch{threw=true;} assert(threw,label); }
// Exact identity: no implicit case folding or whitespace normalization.
assert(read(facts,compiled0,'u_vn').length===0,'IDENTITY_CASE');
assert(read(facts,compiled0,'U_VN ').length===0,'IDENTITY_SPACE');
assert(read(facts,compiled0,null).length===0,'IDENTITY_NULL');
// Bad candidates are not silently converted into a published permissions projection.
mustThrow(()=>compile([...P0,{...P0[2],grantId:'G13'}],T0),'DUP_ACTIVE_SCOPE');
mustThrow(()=>compile([...P0,{...P0[0]}],T0),'DUP_GRANT_ID');
for (const [field,value] of [
  ['principalId',''],['principalId','U_NOT_REGISTERED'],['company','*'],
  ['company',null],['company','10'],['approvalRef',null],
  ['validFrom','2026-12-17 09:00:00'],['validTo',baseFrom],['state','ALL']
]) {
  const p=copy(P0);p[0][field]=value;
  mustThrow(()=>compile(p,T0),'BAD_POLICY_'+field+'_'+value);
}
const malformed=copy(facts);malformed[0].company=null;
mustThrow(()=>read(malformed,compiled0,'U_VN'),'BAD_FACT_SCOPE');
const duplicated=[...facts,{...facts[0]}];
mustThrow(()=>read(duplicated,compiled0,'U_VN'),'FACT_DUPLICATE');
// Lost zero: totals cannot detect F03 disappearing.
const lostZero=fixed('A').filter(f=>f.id!=='F03');
assert(same(totals(lostZero),expectedTotals.A),'ZERO_TOTAL_UNCHANGED');
assert(compare(lostZero,fixed('A')).missing===1,'ZERO_KEY_MISSING');
// Compensation hides payload differences but not the per-key comparison.
const compensated=fixed('A').map(f=>f.id==='F01'?{...f,signedMinor:1200100}:
  f.id==='F02'?{...f,signedMinor:-200100}:{...f});
assert(same(totals(compensated),expectedTotals.A),'COMPENSATED_TOTAL');
assert(compare(compensated,fixed('A')).changed===2,'COMPENSATED_PAYLOAD');
// Company-only matcher is a deliberately wrong toy on the same inert fixture.
const badCompanyOnly=facts.filter(f=>f.company==='VN10');
assert(badCompanyOnly.length===6,'WRONG_NAMESPACE_ROWS');
assert(same(totals(badCompanyOnly),{USD:2000,VND:2600000}),'WRONG_NAMESPACE_TOTAL');
assert(compare(badCompanyOnly,fixed('A')).extra===2,'WRONG_NAMESPACE_EXTRA');
// Stale policy after revocation: time alone cannot correct an old snapshot.
const stale=read(facts,compile(P0,T2),'U_MULTI');
assert(stale.length===7,'STALE_POLICY_ROWS');
assert(compare(stale,fixed('H')).extra===3,'STALE_POLICY_EXTRA');
// Fixed snapshot and instant: reorder/replay must not add business rows.
const replay=read(facts,compile(P0,T0),'U_MULTI');
assert(same(compare(replay,fixed('B')),{missing:0,extra:0,changed:0}),'REPLAY');
const reversed=read([...facts].reverse(),compile([...P0].reverse(),T0),'U_MULTI');
assert(same(labels(reversed),expectedIds.B),'ORDER_INDEPENDENCE');
// Boundary is in the authorization instant, not document date.
const before=read(facts,compile(P0,'2026-12-17T09:59:59Z'),'U_TEMP');
assert(same(labels(before),expectedIds.C),'BEFORE_BOUNDARY');
assert(same(labels(read(facts,compile(P0,T1),'U_TEMP')),expectedIds.G),'AT_BOUNDARY');
assert(instant(T0)===Date.parse('2026-12-17T16:00:00+07:00'),'TIMEZONE_SAME_INSTANT');
console.log('ALL_SYNTHETIC_PERMISSION_ASSERTIONS_PASSED');
```

### 5.1 Cách đọc đầu ra

Các dòng A–H phải khớp bảng expected ở mục 4.4. Cuối cùng có `ALL_SYNTHETIC_PERMISSION_ASSERTIONS_PASSED`. Mã không kiểm tính xác thực của `AP_G01`: nó chỉ yêu cầu chuỗi tham chiếu không rỗng cho hồ sơ APPROVED. Trong thực tế, liên kết với hồ sơ duyệt có thẩm quyền là một cổng ngoài oracle, không thể chứng minh bằng cách đổi tên string.

Hàm `fixed` lấy payload từ fact fixture đã công bố, còn danh sách expected quyền và tổng tiền được nhập độc lập. Đó là lý do vẫn phải tính tay bảng mục 3.2 và 4.4, không coi hai hàm dùng chung một predicate là hai bằng chứng độc lập. Hàm compare chỉ so payload sau khi kiểm uniqueness; nó không xử lý đa tập trùng bằng cách chọn một dòng đại diện.

Trong code, tổng dùng safe integer và chặn overflow. Quy mô fixture nhỏ nên đủ. Không suy rằng JavaScript Number có thể biểu diễn chính xác mọi số tiền quy mô sản xuất. Khi thiết kế môi trường thật phải có data type, precision, scale và ngưỡng kiểm phù hợp.

### 5.2 Ma trận ca âm và cách kết luận

| Ca độc lập | Quan sát mong đợi | Kết luận hợp đồng |
|---|---|---|
| principal `u_vn`, `U_VN ` hoặc NULL | Không có quyền trùng chính xác registry | Không tự sửa ID để tạo quyền; xác minh mapping |
| Thêm G13 trùng active scope của G03 | compile báo lỗi | HOLD candidate, không nhân fact và không tự xóa bằng chứng |
| G01 có company `*`, NULL hoặc `10` | compile báo lỗi | Không diễn giải thành toàn bộ/0010 |
| G01 APPROVED thiếu approvalRef | compile báo lỗi | Chưa đủ hồ sơ theo lab; chuỗi hợp lệ cũng chưa xác thực phê duyệt thật |
| Fact thiếu scope hoặc trùng khóa | Không chạy tiếp phép chứng nhận readback | Không dùng lỗi dữ liệu để làm kết quả quyền có vẻ đúng |
| U_VN mất F03 bằng 0 | Tiền giữ nguyên, missing=1 | HOLD đầy đủ tập được phép |
| F01 tăng 100, F02 giảm 100 | Tiền giữ nguyên, changed=2 | HOLD payload |
| Chỉ lọc company VN10 | 6 dòng; thừa F08/F09; VND2600000, USD2000 | Lộ hai namespace ngoài hợp đồng |
| P0 được dùng tại T2 thay P1 | U_MULTI còn 7 dòng; thừa F04/F05/F11 | Thu hồi chưa được phản ánh đúng policy |
| Nhận lại cùng C17/P0/T0 | Không tăng số fact | Replay của phép tính, không chứng nhận exactly-once của SAP |

Không có ca nào hướng dẫn thử identifier ngẫu nhiên trên tenant. Tất cả đầu vào nằm trong mảng đã biết. Khi áp dụng kiểm thử thật chỉ dùng persona và tập dữ liệu đã được duyệt, không dò danh tính hoặc suy quyền từ dữ liệu nhạy cảm.

### 5.3 Những gì oracle chưa chứng minh

- Định danh current user thực tế của consumer có đúng principal được phép hay không.
- Hồ sơ phê duyệt có thật, còn hiệu lực và đúng người ký hay không.
- Row-level control có gắn đúng object và được áp dụng trên toàn bộ đường đọc hay không.
- Projection quyền, registry và fact có được quan sát tại các phiên bản đã khai báo hay không.
- Cache, phiên, bản sao, export hoặc consumer trước đó được xử lý thế nào sau thu hồi.
- Thời gian lan truyền thu hồi thực tế là bao lâu và có đáp ứng ngưỡng tổ chức yêu cầu hay không.
- Quyền của modeler, người duy trì policy, dịch vụ và người xem có được tách hợp lý hay không.

Không lấp chỗ thiếu bằng câu “SAP sẽ tự lo”. Chưa có bằng chứng cho cổng nào thì giữ UNKNOWN/HOLD cho cổng đó, kể cả mọi phép tính trong bộ nhớ đều PASS.

## 6. Từ hồ sơ quản trị tới thiết kế permissions entity

### 6.1 Hai lớp với hai trách nhiệm khác nhau

**Lớp hồ sơ quyết định** giữ G01–G12, trạng thái, hiệu lực, phê duyệt và lịch sử. **Lớp projection đang hiệu lực** chỉ chứa principalId/system/client/company đủ điều kiện theo hợp đồng. Projection không được trở thành bản sao không có owner hoặc không có mốc tính.

Mẫu projection tại P0/T0 có bốn dòng:

| principalId | system | client | company |
|---|---|---|---|
| U_VN | S4A | 100 | VN10 |
| U_MULTI | S4A | 100 | VN10 |
| U_MULTI | S4A | 100 | VN20 |
| U_TEMP | S4A | 100 | 0010 |

Tại P0/T1, thay đúng dòng U_TEMP/0010 bằng U_TEMP/VN20. Tại P1/T2, bỏ U_MULTI/VN20. Không có dòng cho U_NEW, U_DISABLED hoặc U_UNKNOWN. Một projection rỗng của persona có thể là kết quả đúng; một job không đọc được policy không được giả làm projection rỗng đã tính thành công.

Nếu projection được tính theo lịch, phải biết nó đại diện policy snapshot nào và instant nào. Không gắn chữ “current” lên một bảng tĩnh mà không có kiểm độ mới. Thu hồi khẩn không thể chỉ dựa vào ngày validTo tháng sau; ngưỡng lan truyền và xử lý khi quá ngưỡng cần được phê duyệt riêng.

### 6.2 Phiếu mapping chuẩn bị cho người cấu hình

Tài liệu SAP yêu cầu map cột của object vào mỗi criteria column khi áp dụng DAC. Vì vậy cần một phiếu đủ cặp cột và ý nghĩa, không chỉ ảnh tên DAC. Việc tạo DAC và việc áp vào đúng view là hai phần phải nối được bằng bằng chứng. [SAP: Apply a Data Access Control to a Graphical or SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/apply-a-data-access-control-to-a-graphical-or-sql-view-8f79fc8.md)

| Thành phần dự kiến của lab | Nguồn ý nghĩa | Điều phải kiểm ngoài fixture |
|---|---|---|
| Identifier Column: principalId | Registry/persona của policy | Định dạng thực tế theo IdP và consumer |
| Criteria system | Miền nguồn của company | Không map nhầm target system hoặc tên connection |
| Criteria client | Client của company | Kiểu chuỗi, số 0 đầu và phạm vi thực |
| Criteria company | Mã công ty của fact | Không map label hoặc company của một role khác |
| Protected object | Lớp chi tiết giữ scope đầy đủ | Đường dùng cuối, phiên bản và kế thừa control |
| Policy projection | Hồ sơ đã phê duyệt và tính hiệu lực | Owner, mốc, độ mới, cập nhật/thu hồi được kiểm soát |

Đây là thiết kế để trao đổi, chưa phải chỉ dẫn triển khai được phê duyệt. Nếu sản phẩm chọn một khóa company scope duy nhất thay ba criteria, phải có mapping injective đã kiểm: mỗi bộ nguồn chỉ ứng với đúng identifier và không va chạm. Không đơn giản nối chuỗi không delimiter hoặc cắt mất client cho vừa độ dài.

Một thiết kế nhiều criteria cần kiểm nguyên bộ tuple bằng các ca như F08/F09, không chỉ thử từng cột riêng. Nếu hai dòng quyền cho hai bộ khác nhau bị cấu hình thành các danh sách độc lập làm sinh quyền chéo, kết quả phải HOLD. Oracle dùng Set tuple để nêu tiêu chí expected, không đoán semantics của một cấu hình tenant chưa được quan sát.

### 6.3 Không để join quyền làm nhân tiền

Để diễn đạt **tồn tại một quyền phù hợp**, đầu ra phải chọn fact một lần, không tạo một fact cho mỗi hồ sơ quyền tìm thấy. Oracle dùng membership của Set. Đó là ý nghĩa toán học cần kiểm, không phải yêu cầu thay DAC bằng một phép join thủ công trong mô hình thật.

Nếu thêm G13 trùng G03 rồi một phép inner join thông thường tạo hai bản F04/F05/F11, U_MULTI có 10 dòng thay vì 7. Tổng VND thành 1900000, USD thành 4000 minor: phần VN20 bị cộng thêm 450000/1000. Việc DISTINCT sau join có thể làm hết các bản giống hệt, nhưng không sửa hồ sơ quyền thiếu kiểm soát hoặc bảo đảm mọi measure vẫn đúng. Lab chọn chặn candidate trước khi công bố projection.

Không dùng inner join với bảng text tên công ty để kiểm quyền. Thiếu bản dịch không phải không có quyền; tên giống nhau không có nghĩa cùng company. Quyết định dựa trên identifier đã xác nhận, còn nhãn phục vụ trình bày được kiểm riêng.

### 6.4 Quyền ở đầu ra cần đi cùng kiến trúc đường dùng

Bảo vệ bảng quyền cũng cần phân vai: người duyệt nghiệp vụ, người duy trì dữ liệu quyền, người cấu hình control, người nghiệm thu và consumer. Một người đọc báo cáo không nên có khả năng tự thêm dòng cho chính mình. Không đưa nội dung quyền của mọi persona vào báo cáo thông thường để làm trang “kiểm tra quyền”.

Tài liệu SAP lưu ý vị trí DAC ảnh hưởng khả năng persistence. Vì vậy không được giải quyết hiệu năng bằng cách tự di chuyển hoặc bỏ lớp bảo vệ; cần đánh giá lại lineage, dữ liệu lưu và đường consumer cùng người phụ trách. [SAP: Persisted Views and Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-data-access-control-7a4a983.md)

Trường hợp kiểm không thấy quyền do lỗi mapping không được sửa bằng cấp quyền rộng hơn. Cần phân biệt: identity chưa khớp, object permission thiếu, scope sai, policy chưa hiện hành, hoặc protected path chưa đúng. Bài chỉ yêu cầu xác định bằng chứng còn thiếu và owner, không yêu cầu can thiệp hệ thống.

## 7. Vòng đời cấp mới, thay đổi và thu hồi

### 7.1 Bốn trạng thái hồ sơ không phải bốn mức đọc

Trong lab chỉ APPROVED đủ điều kiện xem xét, sau đó còn kiểm thời gian, registry và scope. PENDING không phải quyền tạm; REJECTED không phải quyền ít hơn; CANCELLED không phải toàn quyền do bỏ điều kiện. U_NEW có hai hồ sơ nhưng không có quyền active nào.

Không dùng thứ tự dòng hoặc updatedAt lớn nhất để giải quyết mọi xung đột. Hai hồ sơ hợp lệ có thể cho hai công ty khác nhau, không phải một hồ sơ thắng một hồ sơ. Một thu hồi đối với G03 cũng không tự thu hồi G02 của U_MULTI; phạm vi thay đổi phải đúng quyết định được duyệt.

### 7.2 Chuyển công ty tại ranh giới

Với U_TEMP, quyền cũ kết thúc và quyền mới bắt đầu đúng T1. Kiểm tối thiểu trước biên, đúng biên và sau biên. Phải thử cả “không còn thấy 0010” và “thấy đúng VN20”. Chỉ có ca dương VN20 không phát hiện người đó vẫn còn giữ 0010.

Không so tổng 12000 minor USD trước biên với 1000 minor USD sau biên rồi kết luận mất tiền. Tập được phép khác nhau; đây không phải một phép đối soát nguồn bị thiếu dữ liệu. Khi cần so hai lần quan sát, giữ metadata policy/instant và danh sách expected từng lần.

### 7.3 Thu hồi và snapshot quyền cũ

P1/T2 yêu cầu U_MULTI mất ba fact của VN20 nhưng vẫn giữ bốn fact của VN10. Phép kiểm đối xứng cần nêu:

- Không còn F04/F05/F11 trong tập được phép hiện tại.
- Không mất F01/F02/F03/F10 là các dòng còn được duyệt.
- Số tiền của các dòng chung không thay đổi.
- Mốc và nội dung chính sách quan sát được phải liên kết với P1, không chỉ timestamp của một job bất kỳ.

Nếu consumer trả đúng B của P0 sau khi P1 phải có hiệu lực, đây là **thừa quyền**, không phải chỉ báo cáo chậm dữ liệu kinh doanh. Không làm mới chữ trên dashboard để gọi là đã thu hồi. Cần owner xử lý đường chính sách, danh tính và consumer theo quy trình; không chuyển sang policy cũ để vượt cổng nghiệm thu.

Một bản export đã tạo trước đó là một hiện vật riêng. Tắt quyền đọc hiện tại không tự chứng minh mọi bản export cũ đã bị xóa hoặc không còn truy cập. Chính sách export, retention và thu hồi hiện vật cần phạm vi riêng; bài không thao tác chúng.

### 7.4 Thiếu chứng cứ không phải bằng chứng deny thành công

Một request lỗi, timeout hoặc màn hình trống không chứng minh DAC đã chặn đúng. Để ghi “không thấy dòng nào theo chính sách” cần quan sát đường đọc hoạt động bình thường, đúng persona và đúng phạm vi expected. Nếu chưa xác minh được những điều này, ghi UNKNOWN cho phép đọc, không ghi PASS deny chỉ vì không có số.

Tương tự, kết quả U_VN nhìn được bốn dòng không đủ chứng minh mọi người khác không thấy. Ma trận cần ít nhất persona có một scope, nhiều scope, chưa được duyệt, inactive, không tồn tại trong registry tổng hợp, mốc đổi phạm vi và mốc thu hồi.

## 8. Sản phẩm mẫu: hồ sơ nghiệm thu thiết kế USER_COMPANY_01

### 8.1 Chuỗi đầu-cuối

Nhóm báo cáo muốn chuẩn bị bảng quyền theo company để công bố một model kiểm soát chứng từ. Đầu vào là fact C17, registry C17 và hồ sơ P0/P1. Người phân tích viết expected mục 4.4 trước, kiểm schema/key và predicate hiệu lực, tạo projection bốn dòng P0/T0, so A–H với chuẩn, sau đó thử các ca âm. Đầu ra không phải một DAC đã triển khai, mà là schema, mapping, bảng kết quả, ngoại lệ và tiêu chí kiểm runtime.

| Quyết định thiết kế | Vì sao chọn | Bằng chứng hoặc phản ví dụ |
|---|---|---|
| ID bất biến và exact-match trong lab | Không cho label hoặc biến đổi string tự cấp quyền | u_vn/U_VN khoảng trắng không khớp |
| Scope là system/client/company | Mã company có thể lặp giữa namespace | F08/F09 bị chặn khỏi tập U_VN |
| Hồ sơ và projection tách grain | Giữ lịch sử duyệt nhưng không nhân chứng từ | Candidate G13 bị giữ lại để xử lý |
| Hiệu lực [from,to), thu hồi theo instant | Chuyển nhiệm vụ không có khoảng chồng do biên | U_TEMP trước/đúng T1 có hai tập expected riêng |
| Đối chiếu key/payload và currency | Count/tổng có thể che sai quyền hoặc sai dữ liệu | Lost-zero và compensated payload không PASS |
| Policy version và data version ghi riêng | Dữ liệu fact không đổi vẫn có thể đổi quyền | P1/T2 loại VN20 mà C17 giữ nguyên |

### 8.2 Biên bản có thể tự kiểm tra

```text
Artifact: LAB_USER_COMPANY_01 / DESIGN_AND_IN_MEMORY_ONLY
Data snapshot: C17; 12 source facts; registry snapshot: C17
Policy comparisons: P0/T0, P0/T1, P1/T2
Company scope: system + client + company
Fact key: system + client + ledger + company + fiscalYear + document + item

At P0/T0:
  U_VN       4 keys; VND=1000000; USD=2000 minor
  U_MULTI    7 keys; VND=1450000; USD=3000 minor
  U_TEMP     3 keys; USD=12000 minor; no VND group
  U_NEW / U_DISABLED / U_UNKNOWN: no allowed fact rows
At P0/T1:
  U_TEMP     3 keys; VND=450000; USD=1000 minor
At P1/T2:
  U_MULTI    4 keys; VND=1000000; USD=2000 minor

Decision: PASS for the stated synthetic contract and cases only.
Candidate duplicate active scope: HOLD, not published by this model.
SAP identity mapping: NOT TESTED
DAC creation, deployment and protected-path enforcement: NOT EXECUTED
Consumer readback and revocation propagation: NOT TESTED
Operational release: HOLD until authorized evidence exists.
```

Không đưa số dòng toàn fixture vào thông báo cho người chỉ được xem một scope. Biên bản mẫu dành cho người kiểm được phép xem dữ liệu tổng hợp này. Trong môi trường thật, nguồn chứng cứ và audience chia sẻ cũng cần được giới hạn.

### 8.3 Bằng chứng còn cần trước nghiệm thu vận hành

| Cổng | Bằng chứng cần có trong đợt kiểm được phép | Nếu chưa có |
|---|---|---|
| Identity | Định danh thực tế, cơ chế xác thực và persona đã duyệt | UNKNOWN; không tự đoán bằng email |
| Policy | Hồ sơ duyệt có thể xác minh, phiên bản projection và instant | HOLD nội dung chính sách |
| Object/config | Đúng protected object, mapping và bản có hiệu lực | HOLD cấu hình, không thử cấp rộng |
| Readback | Tập khóa/payload đúng persona và expected, có ca dương/âm | Chưa chứng nhận tập được phép |
| Thu hồi | Quan sát trước/sau đúng policy và tiêu chí thời gian đã duyệt | Chưa chứng nhận lan truyền thu hồi |
| Audience | Người xem chứng cứ và dữ liệu chỉ ở phạm vi cho phép | Không chia sẻ bản toàn bộ |

SAP phân biệt Save ở design-time với Deploy tạo bản runtime. Vì vậy một ảnh cấu hình đã lưu hoặc báo cáo oracle không chứng minh cấu hình bảo vệ đang có hiệu lực. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

Công cụ View as User có giới hạn về editor, DAC đã deploy và nguồn khác space; không thể mặc nhiên coi một preview là bản sao chính xác của mọi đường consumer. Người kiểm cần chọn phương pháp phù hợp và ghi phần chưa chứng minh. Bài không thực hiện mô phỏng danh tính trên tenant. [SAP: Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md)

### 8.4 Tiêu chí khép kín sản phẩm mẫu

Người nhận hồ sơ phải nối được các đầu ra, không chỉ chạy một hàm trả về số dòng: bảng scope mục 3.2 giải trình nguồn, expected mục 4.4 giải trình quyền, projection mục 6.1 giải trình quyết định hiệu lực, mapping mục 6.2 chuẩn bị cho control, còn biên bản mục 8.2 ghi rõ phần đã và chưa kiểm. Các liên kết đó cùng dùng C17 và đúng P0/P1, không gộp kết quả khác instant thành một tập quyền mới.

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận đúng phạm vi |
|---|---|---|
| C17, registry và P0/T0 đủ schema | Tính eligibility rồi so projection độc lập | Bốn dòng G01/G02/G03/G04; không có grant cho U_NEW hoặc U_DISABLED; mới PASS thiết kế projection |
| U_VN với expected A | So đủ khóa/payload và tổng riêng currency | Bốn khóa F01/F02/F03/F10; missing/extra/changed đều 0; VND1000000/USD2000 minor; giữ dòng F03 bằng 0 |
| Candidate thêm G13 trùng scope active của G03 | Kiểm trước khi công bố projection | HOLD candidate với OVERLAPPING_ACTIVE_GRANT; không tạo mười dòng do join và không tự xóa hồ sơ duyệt |
| U_TEMP trước và đúng T1 theo P0 | Tính hai expected riêng theo khoảng nửa mở | Trước biên chỉ F06/F07/F12; tại biên chỉ F04/F05/F11; không hợp cả hai tập và không đánh giá như mất tiền |
| P1/T2 thu hồi G03, C17 không đổi | So candidate dùng P0 với expected H | Thừa F04/F05/F11, chênh VND450000/USD1000 minor; HOLD thu hồi dù policy cũ vẫn tính được |
| A–H và ca âm đều đạt trong bộ nhớ, chưa có consumer evidence | Kiểm phạm vi kết luận của biên bản | PASS fixture; identity/runtime/thu hồi thực tế còn NOT TESTED hoặc NOT EXECUTED; vận hành HOLD |

**Nhánh ngoại lệ:** Khi registry, projection hoặc bằng chứng chính sách chưa đọc được, không thay bằng một allowlist rỗng rồi ghi PASS deny. Khi candidate chứa scope trùng, không chọn grant cuối, không mở rộng quyền và không tự phát hành policy cũ để vượt cổng. Owner phải làm rõ quyết định và phiên bản được phép; nếu yêu cầu thu hồi đang có hiệu lực mà chưa chứng minh được đường đọc, hồ sơ giữ HOLD vận hành theo quy trình an toàn, không suy ra SAP đã tự fail closed. Bằng chứng chỉ được chuyển cho audience đã được phép xem phạm vi tương ứng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nhìn thấy trên fixture | Cách sửa trong hồ sơ thiết kế |
|---|---|---|
| Chỉ dùng company VN10 | U_VN thấy thêm F08/F09 | Giữ đủ namespace và ca âm khác system/client |
| Cast 0010 thành số | Không còn khớp company gốc hoặc khớp nhầm alias | Giữ string; mapping chuẩn hóa nếu có phải được duyệt |
| Người không có dòng quyền được xem hết | U_NEW/U_UNKNOWN bị mở rộng trái hợp đồng | Quy định absence không grant; có expected rỗng rõ ràng |
| Coi PENDING như APPROVED | U_NEW thấy VN20 | Tách trạng thái, bằng chứng duyệt và hiệu lực |
| Chỉ lọc state, bỏ thời gian | G08/G09 làm lộ quyền tương lai/hết hạn | Viết predicate và thử đúng biên |
| Bỏ registry inactive | U_DISABLED vẫn thấy VN10 theo G07 | Có cổng danh tính active riêng |
| Inner join quyền trùng vào fact | VN20 bị cộng hai lần | Kiểm grain projection và membership không fan-out |
| Lọc mất dòng 0 để số đẹp | U_VN thiếu F03 nhưng tiền khớp | So khóa/payload, giữ zero row |
| So tổng tiền thay kiểm allowed keys | Hai lỗi payload bù nhau có thể trôi qua | Expected độc lập và compare từng khóa |
| Dùng P0 sau thu hồi P1 | U_MULTI giữ VN20 | Gắn policy version với readback và kiểm revoke |
| Timeout được ghi PASS deny | Không biết có đọc được protected path hay không | Tách lỗi truy vấn khỏi kết quả rỗng hợp lệ |
| Bật quyền rộng để sửa “không có số” | Che identity/mapping hoặc cấu hình sai | Điều tra đúng cổng bằng chứng, không tự mở rộng |

## Bài thực hành

Chỉ giải trên giấy hoặc dùng các mảng tổng hợp ở mục 5. Không lấy user, role, token hoặc dữ liệu thật để hoàn tất bài. Các ca dưới độc lập, không cộng dồn biến thể trừ khi đề nêu rõ.

### Bài 1. Lập projection ở mốc chuyển nhiệm vụ

**Đầu vào:** P0, registry C17, T0 và T1. **Đầu ra:** Liệt kê grantId đủ điều kiện tại từng mốc; viết projection principal–scope và expected của U_TEMP. Giải thích vì sao G07 không active dù state APPROVED; vì sao đúng T1 không cộng hai công ty của U_TEMP.

### Bài 2. Điều tra kết quả VN10 có sáu dòng

**Đầu vào:** Tại P0/T0, U_VN nhận F01,F02,F03,F08,F09,F10. **Đầu ra:** Số khóa thừa, nhãn thừa, tổng VND/USD quan sát và chênh lệch so expected. Ghi cặp mapping đang cần kiểm; không khẳng định nguyên nhân runtime khi chỉ có tập kết quả.

### Bài 3. Quyền trùng không được nhân chứng từ

**Đầu vào:** Thêm G13 là bản cùng scope/thời gian/trạng thái của G03 nhưng grantId khác, cùng dùng cho U_MULTI/P0/T0. Một thiết kế sai tạo một dòng fact cho mỗi grant match. **Đầu ra:** Tính số dòng, distinct fact keys và tổng tiền của kết quả sai. Nêu cách compiler lab phản ứng và vì sao không tự xóa G13 như một cách sửa chính sách.

### Bài 4. Hai kết quả có tiền giống nhau

**Đầu vào:** Expected A. Ca Z bỏ F03; ca X tăng F01 thêm 100 và giảm F02 thêm 100 minor VND. **Đầu ra:** Count, tổng tiền, missing/extra/changed của từng ca; chỉ ra cổng phát hiện và kết luận. Hai ca không dùng chung một candidate.

### Bài 5. Thu hồi đúng instant, sai snapshot

**Đầu vào:** P1 yêu cầu G03 thu hồi từ 09:30Z; quan sát T2 dùng lại P0 và trả tập B. **Đầu ra:** Expected tại P1/T2; các khóa thừa và chênh lệch tiền của tập quan sát; hai metadata cần giữ riêng giữa dữ liệu và quyền. Viết một câu bàn giao không tuyên bố đã thu hồi trên SAP.

### Bài 6. Viết tiêu chí nghiệm thu có ca rỗng hợp lệ

**Đầu vào:** Mọi ca A–H của oracle PASS, nhưng chưa có bằng chứng current-user mapping, DAC runtime hoặc consumer. Một người ghi “đã kiểm quyền thật vì U_NEW không thấy dữ liệu trong fixture”. **Đầu ra:** Sửa kết luận; nêu ít nhất bốn bằng chứng cần bổ sung trong đợt thử được duyệt, một ca dương, một ca âm, một ca thu hồi. Phân biệt kết quả rỗng hợp lệ với request thất bại.

<details>
<summary>Gợi ý tự đối chiếu sáu bài thực hành</summary>

**Bài 1.** T0 có G01,G02,G03,G04. T1 có G01,G02,G03,G11. Projection đúng bốn dòng ở mỗi mốc, dòng U_TEMP đổi từ A100_0010 sang A100_VN20. U_TEMP trước biên có F06/F07/F12, USD12000; tại biên có F04/F05/F11, VND450000/USD1000 minor. G07 bị registry inactive loại; khoảng [from,to) khiến G04 không còn hiệu lực tại T1.

**Bài 2.** Có sáu khóa, thừa hai F08/F09. Quan sát VND2600000/USD2000 minor; VND vượt expected 1600000, USD không đổi. Cần kiểm mapping system/client/company và identity/policy/object có hiệu lực. Tập kết quả phù hợp với phản ví dụ chỉ lọc company, nhưng chưa đủ khẳng định runtime thực đã dùng đúng lỗi đó.

**Bài 3.** Có mười dòng, bảy distinct fact keys. F04/F05/F11 mỗi dòng bị tạo thêm một bản; VND1900000/USD4000 minor. Compiler lab báo OVERLAPPING_ACTIVE_GRANT, không trả projection đã chứng nhận. Cần owner xem hai hồ sơ có thực sự trùng hay là lỗi lịch sử; xóa một grant không có căn cứ có thể làm mất bằng chứng duyệt, và DISTINCT không thay cổng quản trị.

**Bài 4.** Z có ba dòng, VND1000000/USD2000, missing1/extra0/changed0 trên khóa chung. X có bốn dòng, cùng tổng, missing0/extra0/changed2. Cả hai HOLD cho tính đúng readback của tập được phép; kiểm key bắt Z, payload bắt X. Tổng tiền chỉ bổ sung, không chứng minh đủ hoặc đúng.

**Bài 5.** Expected H là F01/F02/F03/F10. Tập B thừa F04/F05/F11; VND cao 450000, USD cao 1000 minor. Fact snapshot C17 không đổi, policy phải là P1 tại T2; giữ data cut và policy version/effective instant riêng. Câu bàn giao mẫu: “Mô hình P1/T2 yêu cầu U_MULTI chỉ còn bốn khóa; candidate dùng P0 giữ ba khóa VN20 nên HOLD thu hồi. Chưa có bằng chứng SAP runtime hoặc consumer.”

**Bài 6.** Chỉ PASS cho logic và fixture; vận hành UNKNOWN/HOLD. Cần hồ sơ duyệt và registry; mapping current user; object/criteria và bản runtime có hiệu lực; expected/readback trên đường consumer được phép; quan sát thu hồi cùng ngưỡng thời gian được duyệt; audience chia sẻ chứng cứ phù hợp. Ca dương A, âm D/E/F và thu hồi H là các lựa chọn. Kết quả rỗng chỉ có ý nghĩa khi request thành công, persona/context đúng và expected rỗng được chốt; lỗi hoặc timeout chưa chứng minh deny.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời ngắn trước khi mở gợi ý; không cần thao tác tài khoản hoặc môi trường thật.

1. Vì sao một dòng APPROVED trong hồ sơ chưa đồng nghĩa một dòng xuất hiện trong projection đang hiệu lực? Phân biệt kiểm tính hợp lệ của hồ sơ với xét eligibility.
2. U_MULTI có quyền cho hai company scope. Vì sao phải kiểm nguyên bộ tuple thay vì ghép ba danh sách system, client và company độc lập?
3. Một request không trả dòng vì timeout và một request thành công có expected rỗng khác nhau ở cổng bằng chứng nào? Oracle compile lỗi có chứng minh tenant đang deny-all không?
4. Tại sao không được tự bỏ khoảng trắng hoặc đổi hoa/thường của principal để làm kết quả khớp? Phần nào trong bài là quy ước lab, phần nào phải xác minh theo IdP thật?
5. Nếu posting date của fact không đổi nhưng P1 có thu hồi, tại sao expected hiện tại vẫn thay đổi? Có được dùng tổng chênh lệch đó làm bằng chứng nguồn mất chứng từ không?
6. Một projection có đúng count nhưng scope sai, và một projection đúng nhưng phép join nhân fact, cần hai loại kiểm nào để phân biệt? Vì sao DISTINCT chưa đủ sửa toàn bộ vấn đề?
7. Vì sao lưu thiết kế DAC, oracle PASS và việc thu hồi quyền đọc hiện tại vẫn chưa đủ kết luận một bản export cũ không còn truy cập được?

<details>
<summary>Đáp án gợi ý cho bảy câu tự kiểm tra</summary>

**Câu 1.** APPROVED còn cần approvalRef và schema hợp lệ; eligibility tiếp tục xét registry active, validFrom ≤ t < validTo và revokedAt. G07 là hồ sơ APPROVED nhưng persona inactive, G08 chưa đến hạn và G09 đã hết hạn. Một hồ sơ không hợp lệ phải bị giữ để xử lý; nó khác hồ sơ hợp lệ nhưng chưa đủ điều kiện tại instant này.

**Câu 2.** Chính sách cấp một tổ hợp nguồn cụ thể, không mặc định cấp mọi tổ hợp của các thành phần. Company VN10 có ở cả S4A/100, S4B/100 và S4A/200; kiểm thiếu namespace có thể thêm F08/F09. Cần expected theo tuple và ca chéo; oracle Set tuple chỉ mô tả hợp đồng, không tự xác nhận cách cấu hình criteria thật.

**Câu 3.** Timeout chưa có quan sát hoàn tất đúng đường đọc và ngữ cảnh; expected rỗng chỉ được so khi request thành công và persona/policy/scope đã xác minh. Compile lỗi chỉ nói candidate chưa thể chứng nhận. Nó không triển khai bất kỳ hành vi nào lên SAP, nên không chứng minh deny-all hoặc trạng thái fail closed của tenant.

**Câu 4.** Phép chuẩn hóa tự ý có thể gộp hai identifier hoặc che mapping sai, làm thay danh tính dùng cấp quyền. Lab so exact chuỗi để phơi bày rủi ro; hệ thống thật phải theo định dạng và semantics so sánh đã xác minh của IdP/consumer, với thay đổi mapping được duyệt, không bê quy ước lab thành bảo đảm chung.

**Câu 5.** Lab áp quyền tại instant đọc theo policy hiện hành, không theo posting date. P1/T2 bỏ phạm vi VN20 của U_MULTI nhưng không sửa C17, nên ba khóa và VND450000/USD1000 minor rời tập được phép. Đây là thay đổi quyền, không phải bằng chứng dữ liệu nguồn đã mất; muốn kiểm nguồn phải dùng cùng scope và policy tương ứng.

**Câu 6.** So projection với expected theo principal–scope bắt sai nội dung dù count bằng nhau; so multiplicity/khóa/payload fact sau đọc bắt fan-out. DISTINCT có thể che bản sao giống nhau nhưng không xác thực grant, phục hồi scope sai hoặc bảo đảm các phép tính trước khử lặp chưa bị ảnh hưởng. Giải quyết hồ sơ trùng thuộc owner, không phải bước làm đẹp báo cáo.

**Câu 7.** Save mới là design-time, oracle chỉ kiểm dữ liệu trong bộ nhớ, còn quyền đọc hiện tại và vòng đời hiện vật là hai phạm vi khác. Export đã tạo cần bằng chứng riêng về nơi lưu, audience, retention và cơ chế thu hồi được tổ chức cho phép. Không suy thao tác trên một đường đọc đã xóa hoặc khóa mọi bản sao cũ; bài chưa thực hiện các phép kiểm đó.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng chốt standard space/HANA, protected path và audience; không suy khả năng DAC sang file space hoặc mọi đường đọc.
- [ ] principalId theo mapping được xác nhận; registry active và quyền thao tác object được kiểm riêng với quyền company.
- [ ] Company scope giữ system/client/company và số 0 đầu; fact giữ đủ bảy khóa, không cấp theo label.
- [ ] Hồ sơ quyết định có grantId duy nhất, state và approvalRef có thể xác minh; không coi mã tham chiếu tự tạo là phê duyệt thật.
- [ ] Policy snapshot và instant t tách khỏi data cut C17 và posting date; projection có owner cùng bằng chứng độ mới.
- [ ] Hiệu lực dùng đúng [from,to) của lab; kiểm trước/đúng/sau biên và thu hồi, không tự gán semantics thời gian cho cột SAP.
- [ ] Projection đúng grain principal–scope, không có scope active trùng; absence, NULL và wildcard không được ngầm mở quyền.
- [ ] A–H khớp expected độc lập theo khóa/payload và currency; F03/F12 bằng 0 và các amount âm vẫn được kiểm hiện diện.
- [ ] Có ca khác system/client, trùng grant/fact, payload bù tổng và stale P0 sau P1; không chữa bằng DISTINCT hoặc nới quyền.
- [ ] Kết quả rỗng hợp lệ tách khỏi compile/query lỗi; chưa có readback thành công đúng context thì không ghi PASS deny.
- [ ] Mapping đủ criteria và runtime object/consumer/identity được liên kết; oracle PASS không thay bằng chứng enforcement hoặc lan truyền thu hồi.
- [ ] Biên bản giữ lịch sử, owner, ngưỡng kiểm lại và audience; không có bí mật/dữ liệu thật, thao tác quyền, deploy hoặc tuyên bố đã kiểm SAP runtime.

## 9. Ghi nhớ khi bàn giao

Bảng quyền tốt không phải bảng có nhiều cột nhất. Nó phải giữ được quyết định nào cho **ai**, trên **company scope nào**, tại **instant và phiên bản nào**, rồi chứng minh không có khóa ngoài hợp đồng và không mất các khóa còn được phép.

Từ hồ sơ đến projection, từ projection đến DAC và từ DAC đến consumer là ba quan hệ cần bằng chứng riêng. Oracle kiểm quan hệ đầu theo giả định tổng hợp; không tự chứng minh hai quan hệ còn lại. Mọi sự thay đổi quyền thật, đường dùng hoặc audience phải nằm trong phạm vi được tổ chức cho phép, không phát sinh từ bài tập này.

## Tài liệu tham khảo

Nguồn SAP chính thức được mở và đối chiếu ngày **17/12/2026**. Tên object, fixture, schema hồ sơ, predicate thời gian, ngưỡng và nhãn kết luận trong bài là thiết kế học tập, không phải một cấu hình hoặc chứng nhận mặc định của SAP. Khi áp dụng phải kiểm tài liệu đúng release, loại space, cơ chế định danh và consumer.

1. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): phạm vi permissions entity, loại DAC, giới hạn space và ranh giới bảo vệ.
2. [Create a Single Values Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md): identifier, criteria và nguyên tắc người không có ID tương ứng.
3. [Use Identity Provider Attributes as Identifiers in Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/use-identity-provider-attributes-as-identifiers-in-data-access-controls-40f493f.md): phương án attribute và identifier type, không được fixture dùng.
4. [Apply a Data Access Control to a Graphical or SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/apply-a-data-access-control-to-a-graphical-or-sql-view-8f79fc8.md): mapping criteria và control gắn trên object.
5. [Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md): phân biệt quyền thao tác và phạm vi quản trị.
6. [Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md): quan sát dữ liệu và giới hạn View as User.
7. [Persisted Views and Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-data-access-control-7a4a983.md): ảnh hưởng vị trí control đến persistence.
8. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt định nghĩa đã lưu và bản runtime.
