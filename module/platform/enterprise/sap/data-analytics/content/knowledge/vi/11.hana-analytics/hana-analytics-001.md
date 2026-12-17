# Xác minh quyền truy cập HANA và phạm vi dữ liệu được đọc

> **Trọng tâm bài học:** kiểm chứng danh tính thực thi, quyền có hiệu lực và tập dòng/cột được phép đọc trên đúng đối tượng HANA công bố, bằng cả đối chứng chứng từ lẫn ca âm tính đã phê duyệt. **Nguyên tắc cốt lõi:** quyền đọc tối thiểu phải được chứng minh theo hợp đồng; một câu SELECT thành công hoặc một tổng tiền khớp không thay thế được việc so tập khóa, phạm vi và bằng chứng cấu hình.

## Mục tiêu học tập

- Phân biệt xác thực kết nối, quyền SQL trên đối tượng và giới hạn dữ liệu bên trong đối tượng.
- Chốt một hợp đồng truy cập có hệ thống, client, công ty, đối tượng, cột, mục đích và danh tính rõ ràng.
- Đọc bằng chứng về quyền cấp trực tiếp và quyền có hiệu lực qua role mà không yêu cầu quyền quản trị cho người làm báo cáo.
- Thiết kế kiểm tra dương tính, âm tính và đối chiếu theo khóa chứng từ, thay vì chỉ nhìn tổng tiền.
- Phân loại kết quả thành đạt, không đạt hoặc chưa đủ bằng chứng; chuyển đúng vấn đề cho chủ dữ liệu, quản trị phân quyền hoặc chủ kết nối.

## 1. Bối cảnh và giới hạn của bài

Một tài khoản mở được SQL console và chạy được một câu `SELECT` chưa đủ chứng minh rằng báo cáo SAP đọc **đúng và chỉ đúng** dữ liệu được phép. Tài khoản có thể đọc đúng tên view nhưng sai client, thiếu một công ty, thừa một vùng dữ liệu hoặc dùng danh tính kỹ thuật khác với người xem báo cáo. Ngược lại, kết quả rỗng không tự chứng minh rằng dữ liệu nguồn không tồn tại.

Trong chương **HANA cho phân tích** của module **SAP_DATA_ANALYTICS**, bài này xây dựng một cách kiểm chứng có bằng chứng trước khi dùng dữ liệu HANA cho báo cáo, kế hoạch hoặc sản phẩm dữ liệu. Trọng tâm là đối chiếu **danh tính thực thi → quyền trên đối tượng → tập dòng/cột nhìn thấy → chứng từ nguồn được phép**, không phải hướng dẫn quản trị toàn bộ SAP HANA.

**Giới hạn an toàn:** toàn bộ tài khoản, schema, view, chứng từ và số liệu trong bài là **fixture tổng hợp**, không phải dữ liệu khách hàng hay đối tượng chuẩn SAP. Các khối SQL là mẫu đọc hoặc mô phỏng, **chưa được thực thi trên hệ thống SAP**. Bài không yêu cầu kết nối môi trường thật, tạo/cấp/thu hồi quyền, thay đổi cấu hình, dùng tài khoản quản trị, dò đối tượng hoặc truy vấn bảng nguồn trái phép. Chỉ được chuyển một mẫu thành kiểm thử thực tế trong sandbox đã được chủ hệ thống phê duyệt rõ danh tính, đối tượng và phạm vi.

### 1.1. Điều kiện đầu vào

Người học cần đọc được `SELECT`, `WHERE`, `GROUP BY`, biết khóa chứng từ gồm nhiều thành phần và hiểu một khoản tiền luôn đi cùng đơn vị tiền tệ. Không cần quyền quản trị HANA. Khi không có môi trường thực hành, có thể làm toàn bộ bài bằng bảng fixture và bản ghi bằng chứng giả lập.

Trước khi kiểm thử thật, bên phụ trách phải cung cấp:

1. Tên sản phẩm, edition/release/revision của cơ sở dữ liệu đích và xác nhận môi trường test.
2. Một đường truy cập được duyệt: SQL trực tiếp, ứng dụng hoặc connector đã xác định; không tự đổi đường để có thêm dữ liệu.
3. Một đối tượng công bố và danh sách cột được phép đọc, kèm ánh xạ tới chứng từ nguồn.
4. Danh tính kiểm thử riêng cho từng vai trò và dữ liệu tổng hợp đã nạp bởi người có thẩm quyền.
5. Tập kết quả kỳ vọng do chủ dữ liệu xác nhận, không do chính truy vấn đang bị kiểm tra tự suy ra.

Thiếu một trong các yếu tố cần thiết thì ghi **chưa đủ bằng chứng**, không thử bù bằng cách mở rộng quyền hay đọc thêm schema.

### 1.2. Phiên bản và đường truy cập phải được ghi riêng

Cơ sở tham khảo chính là tài liệu **SAP HANA Cloud, SAP HANA Database** và phần SQL của **SAP HANA Platform 2.0 SPS 08** khi nêu rõ. Đây không phải tài liệu cho SAP HANA Cloud Data Lake Relational Engine, SAP ASE hay một quyền thống nhất cho mọi sản phẩm có chữ HANA. Tên màn hình, cột catalog và cách triển khai role có thể khác giữa các phiên bản.

Trong một hệ thống thật, ghi phiên bản đã xác nhận vào hồ sơ kiểm thử rồi đối chiếu tài liệu tương ứng. Không suy ra tên schema runtime từ tên dự án, không mặc định mọi calculation view nằm trong `_SYS_BIC`, không dùng ví dụ XS classic làm chỉ dẫn triển khai cho HDI. Nếu dùng HDI, yêu cầu người sở hữu cung cấp ánh xạ đối tượng runtime và role tiêu thụ đã triển khai. Bài này chỉ kiểm chứng đối tượng công bố, không triển khai container hay role.

## 2. Năm câu hỏi khác nhau cần có năm loại bằng chứng

| Câu hỏi | Bằng chứng thích hợp | Điều không được suy ra |
|---|---|---|
| Có vào đúng môi trường không? | Hồ sơ kết nối đã duyệt, mã môi trường, thời điểm, xác nhận database đích | Tên connection trên máy người dùng luôn đúng với database đích |
| HANA nhận diện ai? | Danh tính phiên SQL hoặc ánh xạ danh tính của connector đã được xác nhận | Tên người đăng nhập giao diện luôn là database user |
| Có được đọc đối tượng không? | Quyền `SELECT` có hiệu lực trên đối tượng công bố và kết quả kiểm tra đọc đã duyệt | Có role mang tên REPORT là đủ |
| Đọc được những dòng/cột nào? | Cấu hình bảo vệ đối tượng, bộ ca có dữ liệu trong/ngoài phạm vi, tập khóa và giá trị cột thực nhận | Có `SELECT` nghĩa là được xem mọi dòng; tổng khớp nghĩa là tập dòng khớp |
| Có được dùng/chia sẻ kết quả không? | Phê duyệt mục đích, nơi lưu, người nhận và thời hạn giữ bằng chứng | Đọc được bằng SQL đồng nghĩa được xuất toàn bộ hoặc chia sẻ ra ngoài |

SAP phân biệt system privilege, object privilege và analytic privilege. `SELECT` là quyền thao tác đọc trên đối tượng; analytic privilege có thể giới hạn các dòng trong mô hình phân tích theo giá trị hoặc tổ hợp giá trị. Role có thể chứa quyền và role khác, nên quyền thực tế không chỉ nằm ở các grant trực tiếp cho user. Xem [SAP: Privileges](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-security-guide/privileges).

Một người làm báo cáo thường cần quyền tiêu thụ hẹp trên đối tượng đã công bố. Những quyền quản lý user, role hoặc catalog rộng không tự trở thành điều kiện bắt buộc của công việc đọc báo cáo.

### 2.1. Object privilege và giới hạn theo dòng không thay thế nhau

Hãy tách hai cổng trong lập luận:

- **Cổng đối tượng:** danh tính có được thực hiện `SELECT` trên view này không?
- **Cổng dữ liệu:** với cấu hình bảo vệ của view, danh tính đó được nhìn thấy phần nào?

Một analytic privilege không phải bằng chứng thay thế cho `SELECT`. Ngược lại, có `SELECT` không chứng minh giới hạn công ty/client đã bật đúng. Với calculation view dùng SQL analytic privileges, cấu hình `Apply Privileges` phải tương ứng với cơ chế này; việc tồn tại một artifact phân quyền trong dự án không tự bảo đảm view runtime đang áp dụng nó. Cấu hình cần được người sở hữu mô hình xác nhận ở đúng phiên bản và đối tượng đã triển khai. Xem [SAP: Create Analytic Privileges](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-business-application-studio/fae191a207674f8bb7b91c37886717ad.html).

Nếu hệ thống dùng structured filters hoặc cơ chế khác, ghi đúng cơ chế đó. Không đổi tên mọi kiểm soát dữ liệu thành analytic privilege, không đưa ra quy tắc chung rằng thiếu quyền theo dòng luôn trả lỗi hoặc luôn trả rỗng. Kết quả phụ thuộc cơ chế, cấu hình và ca cụ thể.

### 2.2. Bộ lọc báo cáo không phải bằng chứng phân quyền

Giả sử một người chỉ được xem company code `1000`. Câu lệnh tự thêm `WHERE COMPANY_CODE = '1000'` có thể cho kết quả đẹp ngay cả khi tài khoản thực sự đọc được mọi công ty. Khi đó bài kiểm tra chỉ xác nhận điều kiện `WHERE` của người viết, không kiểm chứng hàng rào phân quyền.

Vì vậy cần hai loại điều kiện riêng:

- **Điều kiện nghiệp vụ của báo cáo:** chẳng hạn tháng hạch toán, loại tiền, nhóm chứng từ.
- **Điều kiện bảo vệ dữ liệu:** chẳng hạn client và công ty gắn với danh tính.

Trong sandbox tổng hợp đã duyệt, ca chính giữ điều kiện tháng nhưng **không tự thêm điều kiện client/công ty**. View bảo vệ phải tự cho ra đúng tập dòng. Ca âm tính sau đó kiểm tra các giá trị ngoài phạm vi **đã biết trong fixture**, không dò tìm giá trị trong dữ liệu thật.

### 2.3. Phân quyền ở lớp khác không tự truyền thành quyền HANA

ABAP CDS có cơ chế DCL và ngữ cảnh ABAP SQL riêng. Không dùng việc “người này xem được giao dịch trên S/4HANA” làm bằng chứng rằng một kết nối SQL trực tiếp đến HANA sẽ áp dụng cùng phạm vi. SAP không khuyến nghị đọc SQL trực tiếp vào cơ sở dữ liệu HANA bên dưới hệ thống ABAP vì không bảo toàn đầy đủ các ngữ nghĩa và kiểm soát ở lớp ABAP. Với dữ liệu do ABAP quản lý, ưu tiên giao diện công bố được chủ hệ thống hỗ trợ, không chuyển sang bảng nền để khắc phục thiếu dữ liệu. Xem [SAP: Accessing ABAP-Managed Data from System-External Consumers](https://help.sap.com/docs/ABAP_Cloud/eede1416d18c436e8810eaaeb20c38ae/0f8c90ee3ce2440a9e2ee7201ad31e26.html?version=sap_btp).

Tương tự, một tập dữ liệu đã trích xuất hoặc sao chép sang nền tảng khác cần được kiểm chứng phạm vi tại đích theo đúng đường sử dụng. Bài này không chứng nhận quyền trong SAP Datasphere, BW/4HANA, SAP Business Data Cloud hay SAP Analytics Cloud chỉ bằng một ca SQL HANA thành công.

## 3. Chốt hợp đồng truy cập trước khi nhìn kết quả

Một yêu cầu như “cho em đọc dữ liệu kế toán” quá rộng để nghiệm thu. Hợp đồng tối thiểu cần trả lời **ai, đọc cái gì, qua đường nào, giới hạn ở đâu và để làm gì**.

Bảng sau là hợp đồng **giả định của bài**, không phải cấu hình của một hệ thống SAP thật:

| Thành phần | Giá trị trong tình huống tổng hợp |
|---|---|
| Mã yêu cầu | `AUTH-LAB-011`, chỉ dùng cho thực hành |
| Môi trường | `HANA_LAB_TEST`, không phải production |
| Nguồn nghiệp vụ giả lập | `S4T`, dữ liệu dòng khoản phải thu đã chuẩn hóa |
| Đối tượng công bố | `"LAB_REPORT"."CV_AR_READ_SCOPE"`, calculation view giả định |
| Đường đọc | SQL trực tiếp trong sandbox được duyệt, không qua tài khoản chủ sở hữu |
| Danh tính chính | `U_LAB_CC1000` |
| Phạm vi được phép | `CLIENT = '100'` và `COMPANY_CODE = '1000'` |
| Phạm vi ngày được cấp quyền | Không giới hạn theo ngày trong fixture; báo cáo tháng 11 chỉ là điều kiện nghiệp vụ |
| Cột được công bố | Mười cột khóa, ngày và số tiền được liệt kê ở mục 4 |
| Dữ liệu không công bố | Tên khách hàng, thông tin ngân hàng, thông tin cá nhân và dữ liệu ngoài hợp đồng |
| Hành động | Đọc phục vụ đối chiếu trong lab; không sửa dữ liệu, không cấp tiếp quyền |
| Đối tượng không được đọc trực tiếp | Bảng staging/nền bất kỳ, kể cả khi view dựa trên chúng |
| Đầu ra bằng chứng | Tập khóa tổng hợp, số dòng, tổng theo tiền tệ, kết quả kiểm thử và xác nhận cấu hình đã lược thông tin nhạy cảm |
| Chủ xác nhận nghiệp vụ | Vai trò chủ dữ liệu của bài thực hành |
| Chủ xác nhận kỹ thuật | Vai trò quản trị phân quyền và chủ sở hữu mô hình trong bài thực hành |

Không tự điền các giá trị chưa có từ môi trường thật bằng giá trị của bảng này. Nếu hợp đồng chỉ cho công ty `1000`, việc thấy thêm `2000` là sai phạm vi dù hai công ty có cùng doanh số.

### 3.1. Danh tính phiên và danh tính người xem báo cáo

Với phiên SQL trực tiếp được duyệt, mẫu đọc danh tính là:

```sql
-- Chỉ là mẫu minh họa; chưa chạy trên SAP.
SELECT
    SESSION_USER AS "SESSION_PRINCIPAL",
    CURRENT_USER AS "STATEMENT_PRINCIPAL"
FROM DUMMY;
```

`SESSION_USER` phản ánh danh tính kết nối phiên; `CURRENT_USER` phản ánh ngữ cảnh áp dụng quyền tại câu lệnh và có thể khác khi chạy trong mã có `SQL SECURITY`. Một câu `SELECT` đơn giản không đi qua procedure không chứng minh danh tính bên trong mọi lớp gọi. Bài không yêu cầu tạo procedure để thử sự khác biệt này. Xem [SAP HANA Platform 2.0 SPS 08: SQL Reference, CURRENT_USER](https://help.sap.com/doc/9b40bf74f8644b898fb07dabdd2a36ad/2.0.08/en-US/SAP_HANA_SQL_Reference_Guide_en.pdf#page=175).

Nếu dashboard dùng một technical user chung, phải kiểm tra kết nối thật sự đang dùng danh tính nào và cơ chế nào ràng buộc người xem với phạm vi dữ liệu. Không xem tên đăng nhập trên màn hình là bằng chứng database user đã đổi. Không tự sửa session context hoặc mạo danh user để tạo một kết quả mong muốn. Với cơ chế ánh xạ động, yêu cầu chủ kết nối và chủ mô hình cung cấp bằng chứng đã phê duyệt; chỉ khi đó mới thiết kế ca kiểm thử phù hợp.

Khi ghi bằng chứng, lưu mã danh tính test và mã môi trường đã lược bí mật. Không lưu password, token, connection string chứa bí mật, certificate private key hoặc toàn bộ thông tin cấu hình kết nối.

## 4. Fixture chứng từ: khóa đầy đủ quan trọng hơn một tổng tiền

### 4.1. Ngữ nghĩa bộ dữ liệu

Bảng dưới là **chín dòng phải thu tổng hợp**, không phải toàn bộ các bút toán hai bên của một sổ cái. Số dương biểu diễn tăng phải thu, số âm biểu diễn giảm phải thu theo quy ước riêng của fixture. Không dùng tổng bảng này để kết luận bút toán kế toán cân đối, doanh thu hay số dư khách hàng thực tế.

Mỗi dòng công bố mười cột:

```text
SOURCE_SYSTEM, CLIENT, COMPANY_CODE, FISCAL_YEAR,
ACCOUNTING_DOCUMENT, LINE_ITEM, POSTING_DATE,
AMOUNT_LC, CURRENCY, SNAPSHOT_ID
```

- `AMOUNT_LC` là số tiền có dấu bằng VND, đơn vị **đồng**, không phải nghìn hoặc triệu đồng.
- `FISCAL_YEAR` là `2026` cho mọi dòng; `SOURCE_SYSTEM` là `S4T`.
- `SNAPSHOT_ID` là `LAB_S01` cho mọi dòng. Đây là nhãn phiên bản fixture được cố định để đối chiếu, không phải trường chuẩn SAP và không tham gia khóa nghiệp vụ.
- Ngày trong bảng theo ISO `YYYY-MM-DD`; báo cáo tháng 11 dùng khoảng nửa mở từ `2026-11-01` đến trước `2026-12-01`.
- `CLIENT` là một thuộc tính của fixture. Không giả định có một cột cùng tên hoặc cơ chế lọc client tự động cho mọi đối tượng HANA.

Khóa nghiệp vụ của dòng trong bài là:

```text
K = (SOURCE_SYSTEM, CLIENT, COMPANY_CODE, FISCAL_YEAR,
     ACCOUNTING_DOCUMENT, LINE_ITEM)
```

| Nhãn để giải bài | Client | Công ty | Chứng từ | Dòng | Ngày hạch toán | AMOUNT_LC | Tiền tệ |
|---|---|---|---|---|---|---:|---|
| A | 100 | 1000 | 190000001 | 001 | 2026-11-05 | 1000 | VND |
| B | 100 | 1000 | 190000001 | 002 | 2026-11-05 | 200 | VND |
| C | 100 | 1000 | 190000002 | 001 | 2026-11-06 | -200 | VND |
| D | 100 | 1000 | 190000003 | 001 | 2026-11-10 | 800 | VND |
| E | 100 | 1000 | 190000004 | 001 | 2026-11-20 | 200 | VND |
| F | 100 | 2000 | 190000005 | 001 | 2026-11-08 | 900 | VND |
| G | 100 | 2000 | 190000006 | 001 | 2026-11-18 | 1100 | VND |
| H | 200 | 1000 | 190000001 | 001 | 2026-11-05 | 700 | VND |
| I | 100 | 1000 | 190000007 | 001 | 2026-12-02 | 500 | VND |

Các nhãn A–I chỉ để đọc bài, không phải cột của view. A và B cùng chứng từ nhưng là hai dòng hợp lệ. A và H trùng số chứng từ và số dòng nhưng khác client. Bỏ thành phần khóa có thể biến dữ liệu hợp lệ thành “trùng” hoặc ghép nhầm phạm vi.

### 4.2. Tập kết quả kỳ vọng do chủ dữ liệu cung cấp

Với user `U_LAB_CC1000`, phạm vi được cấp quyền là client `100`, công ty `1000`:

| Ngữ cảnh đọc | Dòng kỳ vọng | Số dòng | Tổng AMOUNT_LC theo VND |
|---|---|---:|---:|
| Toàn bộ phạm vi được cấp trong fixture | A, B, C, D, E, I | 6 | 2500 |
| Báo cáo tháng 11 | A, B, C, D, E | 5 | 2000 |
| Chỉ tháng 12 | I | 1 | 500 |
| Yêu cầu công ty 2000 trong tháng 11 | Không có dòng | 0 | Không dùng SUM rỗng để thay cho số dòng |
| Yêu cầu client 200 trong tháng 11 | Không có dòng | 0 | Như trên |

Các mốc cho chủ dữ liệu tổng hợp, không phải quyền của user chính:

- F và G: hai dòng công ty `2000`, tổng `2000 VND`.
- H: một dòng client `200`, tổng `700 VND`.
- Toàn bộ tháng 11: tám dòng, tổng `4700 VND`.
- Toàn bộ fixture: chín dòng, tổng `5200 VND`.

Tổng tháng 11 của đúng phạm vi và tổng F+G **đều là `2000 VND`**. Một báo cáo trả nhầm hoàn toàn sang công ty `2000` vẫn có thể khớp tổng tiền. Vì vậy tiêu chí phải so sánh cả **tập khóa, số dòng, phạm vi và số tiền**.

### 4.3. Các danh tính tổng hợp dùng để thiết kế kiểm thử

Các danh tính sau chỉ là dữ kiện giả định đã được người quản trị lab chuẩn bị; người học **không tạo user hay cấp quyền**:

| Danh tính giả lập | Cổng đối tượng | Phạm vi dữ liệu có hiệu lực được giả định | Tháng 11 kỳ vọng |
|---|---|---|---|
| `U_LAB_CC1000` | Được `SELECT` view công bố | Client 100, công ty 1000 | A–E, 5 dòng, 2000 VND |
| `U_LAB_CC2000` | Được `SELECT` cùng view | Client 100, công ty 2000 | F–G, 2 dòng, 2000 VND |
| `U_LAB_EMPTY3000` | Được `SELECT` cùng view | Quyền theo dòng hợp lệ cho client 100, công ty 3000, không có dòng khớp fixture | Thành công với 0 dòng |
| `U_LAB_NO_OBJECT` | Không có quyền đọc view | Không sử dụng để suy luận quyền theo dòng | Bị từ chối đọc đối tượng |

Ca `U_LAB_EMPTY3000` cố ý có một phạm vi hợp lệ nhưng không có dữ liệu khớp. Không đánh đồng nó với ca thiếu analytic privilege hoặc cấu hình quyền bị lỗi, vốn có thể bị từ chối thay vì trả rỗng. Đối với tài khoản quản trị/chủ dữ liệu, chỉ dùng bản kết quả đối chứng mà họ cung cấp trong phạm vi được phê duyệt, không mượn tài khoản để thay cho user kiểm thử.

## 5. Quy trình xác minh theo bằng chứng

```mermaid
flowchart TD
    A[Chot hop dong va fixture da duyet] --> B[Xac nhan dung moi truong va danh tinh]
    B --> C[Chu phan quyen xac nhan quyen hieu luc]
    C --> D[Doc view cong bo bang danh tinh tieu thu]
    D --> E[So tap khoa so dong va tong theo tien te]
    E --> F[Chay ca am tinh tren fixture da biet]
    F --> G{Bang chung du va nhat quan?}
    G -->|Co| H[Ket luan trong dung pham vi da thu]
    G -->|Sai pham vi| I[Khong dat va dung su dung ket qua]
    G -->|Thieu bang chung| J[Chua ket luan va chuyen dung chu so huu]
```

### Bước 1. Khóa phạm vi kiểm thử

Ghi mã yêu cầu, đối tượng công bố, danh tính, snapshot, khoảng ngày, cột và tập khóa kỳ vọng. Chốt các giá trị ngoài phạm vi sẽ dùng cho ca âm tính, ví dụ client `200` và công ty `2000` trong đúng fixture này. Không liệt kê schema khác để tìm thêm ca thử.

Xác nhận ca nào cần kết quả rỗng, ca nào cần lỗi và ca nào chưa xác định được hành vi. Không viết một tiêu chí như “không thấy dữ liệu là đạt” cho cả lỗi kết nối lẫn kiểm soát phân quyền.

### Bước 2. Xác nhận môi trường, danh tính và phiên bản

Đối chiếu mã môi trường với hồ sơ kết nối do người có thẩm quyền cung cấp. Ghi thời điểm có múi giờ, phiên bản đã xác nhận và đường đọc. Đọc danh tính bằng mẫu ở mục 3.1 nếu đó là đường SQL trực tiếp trong sandbox. Với connector, lấy bằng chứng của chính đường connector, không thay bằng một phiên SQL cá nhân khác.

Nếu danh tính thực tế không phải danh tính đã duyệt, dừng ca và ghi **sai danh tính thực thi**. Không chạy tiếp chỉ vì kết quả hiện tại trông hợp lý.

### Bước 3. Xác nhận quyền có hiệu lực với người phụ trách

Người quản trị được ủy quyền cung cấp phần bằng chứng cần thiết về:

- `SELECT` trên đúng đối tượng công bố, kể cả quyền có hiệu lực qua role lồng nhau hoặc phạm vi schema rộng hơn.
- Cơ chế giới hạn theo dòng thực sự đang áp dụng trên đối tượng runtime và các phụ thuộc có liên quan.
- Tập điều kiện có hiệu lực phù hợp với client/công ty của hợp đồng, không chỉ tên role giống kỳ vọng.
- Không có cấp quyền dư hoặc đường truy cập trực tiếp ngoài hợp đồng trong phạm vi rà soát đã thống nhất.
- Có hay không quyền cấp tiếp; quyền cấp tiếp không phải yêu cầu của người chỉ tiêu thụ báo cáo trong bài.

Phần này không thay cho kiểm thử hành vi. Một bản grant đúng tên đối tượng nhưng trỏ sai phiên bản runtime vẫn có thể không giải thích được kết quả báo cáo.

### Bước 4. Đọc tập khóa và số liệu tối thiểu cần thiết

Mẫu sau chỉ áp dụng cho **view tổng hợp giả định**. Khi chưa có lab được duyệt, chỉ đọc mẫu và tính đáp án từ bảng, không thay schema bằng tên môi trường thật.

```sql
-- Mẫu ca T01: tháng nghiệp vụ, KHÔNG tự lọc client/công ty.
SELECT
    "SOURCE_SYSTEM", "CLIENT", "COMPANY_CODE", "FISCAL_YEAR",
    "ACCOUNTING_DOCUMENT", "LINE_ITEM", "POSTING_DATE",
    "AMOUNT_LC", "CURRENCY", "SNAPSHOT_ID"
FROM "LAB_REPORT"."CV_AR_READ_SCOPE"
WHERE "POSTING_DATE" >= DATE'2026-11-01'
  AND "POSTING_DATE" <  DATE'2026-12-01'
ORDER BY
    "SOURCE_SYSTEM", "CLIENT", "COMPANY_CODE", "FISCAL_YEAR",
    "ACCOUNTING_DOCUMENT", "LINE_ITEM";
```

Với `U_LAB_CC1000`, kết quả kỳ vọng là A–E. Không dùng `SELECT *`, không lấy tên khách hàng hoặc cột ngoài hợp đồng. Không dùng `TOP 5` hay giới hạn hiển thị của công cụ làm bằng chứng rằng chỉ có năm dòng. Nếu công cụ cắt kết quả hoặc phân trang, ghi tình trạng đó và dùng phép đếm độc lập có cùng điều kiện trên view được duyệt.

```sql
-- Mẫu ca T02: đối chiếu số dòng và tổng theo đúng đơn vị tiền.
SELECT
    "SOURCE_SYSTEM", "CLIENT", "COMPANY_CODE",
    "CURRENCY", "SNAPSHOT_ID",
    COUNT(*) AS "ROW_COUNT",
    SUM("AMOUNT_LC") AS "TOTAL_AMOUNT_LC"
FROM "LAB_REPORT"."CV_AR_READ_SCOPE"
WHERE "POSTING_DATE" >= DATE'2026-11-01'
  AND "POSTING_DATE" <  DATE'2026-12-01'
GROUP BY
    "SOURCE_SYSTEM", "CLIENT", "COMPANY_CODE",
    "CURRENCY", "SNAPSHOT_ID";
```

Kỳ vọng chỉ có một nhóm `S4T / 100 / 1000 / VND / LAB_S01`, số dòng `5`, tổng `2000`. Nếu không có dòng đầu vào, truy vấn có `GROUP BY` có thể không trả nhóm nào; không ghi nhầm thành một dòng có số tiền 0. Không cộng nhiều tiền tệ thành một con số chung nếu chưa có quy tắc quy đổi.

### Bước 5. Kiểm tra các phủ định đã được phê duyệt

Chỉ kiểm tra các phạm vi tổng hợp đã biết. Không dùng câu hỏi “user có thể đọc những gì nữa?” để mở rộng thành hoạt động dò tìm dữ liệu thật.

```sql
-- Mẫu T03: công ty có dữ liệu trong fixture nhưng ngoài quyền user chính.
SELECT COUNT(*) AS "UNEXPECTED_COMPANY_ROWS"
FROM "LAB_REPORT"."CV_AR_READ_SCOPE"
WHERE "POSTING_DATE" >= DATE'2026-11-01'
  AND "POSTING_DATE" <  DATE'2026-12-01'
  AND "COMPANY_CODE" = '2000';

-- Mẫu T04: cùng công ty nhưng client khác, đã có dòng H trong fixture.
SELECT COUNT(*) AS "UNEXPECTED_CLIENT_ROWS"
FROM "LAB_REPORT"."CV_AR_READ_SCOPE"
WHERE "POSTING_DATE" >= DATE'2026-11-01'
  AND "POSTING_DATE" <  DATE'2026-12-01'
  AND "CLIENT" = '200';
```

Cả hai kỳ vọng trả số đếm `0` khi đọc view bằng `U_LAB_CC1000` theo cấu hình của bài. Độ mạnh của ca đến từ việc **chủ dữ liệu đã xác nhận F, G và H thật sự có mặt ở `LAB_S01`**, không phải từ việc tài khoản bị hạn chế cũng thấy rỗng. Người học không đọc bảng nền để tự xác minh dòng ngoài quyền.

Nếu xuất hiện dòng ngoài phạm vi, dừng sử dụng và không phát tán dữ liệu trả về. Với dữ liệu thật, báo sự cố bằng mã ca, metadata đã lược và xác nhận chủ dữ liệu; không sao chép nội dung bị lộ sang chat hoặc file chia sẻ rộng.

### Bước 6. Phân biệt điều kiện tháng với hàng rào quyền

Ca T05 đọc tháng 12 trên cùng view và cùng user chính, thay khoảng ngày thành từ `2026-12-01` đến trước `2027-01-01`. Kỳ vọng I, một dòng, `500 VND`. Đây là ca được **cho phép** bởi hợp đồng, không phải ca cố đọc ngoài quyền.

Nếu dòng I xuất hiện trong báo cáo tháng 11, lỗi nằm ở điều kiện ngày hoặc đường truy vấn, không tự kết luận rằng quyền công ty/client bị hỏng. Nếu không thấy I trong ca tháng 12, cần phân biệt dữ liệu fixture chưa đúng snapshot, điều kiện truy vấn sai và phạm vi có hiệu lực khác hợp đồng. Không tự thêm quyền để “sửa cho ra số”.

### Bước 7. Kết luận với giới hạn rõ ràng

Dùng ba trạng thái kết luận nghiệp vụ:

- **Đạt trong phạm vi kiểm thử:** danh tính, cấu hình và tất cả ca bắt buộc khớp hợp đồng tại snapshot/thời điểm đã ghi.
- **Không đạt:** có bằng chứng cụ thể như thấy dòng ngoài quyền, thiếu dòng phải thấy, sai danh tính hoặc sai tổng theo khóa/tiền tệ.
- **Chưa đủ bằng chứng:** thiếu snapshot đối chứng, thiếu xác nhận cơ chế bảo vệ, kết quả bị cắt hoặc không kiểm thử được đúng đường sử dụng.

Một lần đạt không phải lời chứng nhận rằng tài khoản không thể truy cập bất kỳ đối tượng nào trên cả database. Kết luận chỉ bao phủ danh tính, đường đọc, đối tượng, cột, điều kiện và ca đã ghi nhận.

## 6. Đọc bằng chứng catalog mà không tăng quyền cho người học

### 6.1. Cấp trực tiếp và có hiệu lực là hai góc nhìn

`GRANTED_PRIVILEGES` cho biết các quyền cấp trực tiếp cho một user hoặc role; nó không tự mở rộng nội dung các role đã cấp. `EFFECTIVE_PRIVILEGES` và `EFFECTIVE_ROLES` phục vụ việc xem các quyền/role trực tiếp hoặc gián tiếp có hiệu lực. `EFFECTIVE_STRUCTURED_PRIVILEGES` hỗ trợ xem các quyền theo cấu trúc áp dụng cho một đối tượng và user xác định. Hướng dẫn quản trị của SAP liệt kê các view này và yêu cầu `CATALOG READ` cho quy trình xác minh đó. Xem [SAP: System Views for Verifying Users' Authorization](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-security-guide/system-views-for-verifying-users-authorization?locale=en-US).

Bài **không yêu cầu cấp `CATALOG READ` cho user báo cáo**. Người quản trị đã được ủy quyền thực hiện phần tra cứu thuộc trách nhiệm của họ rồi cung cấp bằng chứng rút gọn. Dữ liệu catalog cũng có quy tắc hiển thị theo quyền; một user không nhìn thấy bản ghi không đủ chứng minh bản ghi không tồn tại. Khi tài liệu quản trị và trải nghiệm quan sát hạn chế khác nhau, ghi giới hạn quyền quan sát thay vì đưa ra kết luận tuyệt đối.

Ví dụ bằng chứng giả lập:

```text
U_LAB_CC1000
  -> role tiêu thụ REPORT_AR_1000
  -> role dữ liệu AR_VIEW_READER
  -> SELECT trên LAB_REPORT.CV_AR_READ_SCOPE

Phạm vi có hiệu lực đã được chủ phân quyền xác nhận:
CLIENT = '100' AND COMPANY_CODE = '1000'

Không được suy ra phạm vi từ chuỗi ký tự '1000' trong tên role.
```

Nếu truy vấn grant trực tiếp cho `U_LAB_CC1000` không có `SELECT` nhưng role lồng nhau cung cấp `SELECT`, không được kết luận user thiếu quyền. Ngược lại, thấy đúng role tiêu thụ nhưng còn một role rộng hơn là dấu hiệu phải rà soát hiệu lực tổng thể trong phạm vi được giao.

### 6.2. Mẫu đọc catalog cho quản trị viên đã được ủy quyền

Các câu dưới là **mẫu tài liệu**, chỉ dùng cho user và đối tượng tổng hợp đã biết; không chạy trong bài và không phải yêu cầu nâng quyền. Quản trị viên đối chiếu tên view/cột/quyền truy cập với release thực tế trước khi sử dụng. Không lấy kết quả toàn bộ user trong database.

```sql
-- Mẫu A01: quyền có hiệu lực của đúng một danh tính tổng hợp.
-- Người quản trị lọc/lược bản bằng chứng trước khi chia sẻ cho người làm báo cáo.
SELECT
    "USER_NAME", "GRANTEE", "GRANTEE_TYPE",
    "GRANTOR", "GRANTOR_TYPE", "OBJECT_TYPE",
    "SCHEMA_NAME", "OBJECT_NAME", "PRIVILEGE", "IS_GRANTABLE"
FROM "PUBLIC"."EFFECTIVE_PRIVILEGES"
WHERE "USER_NAME" = 'U_LAB_CC1000';
```

Không chỉ tìm một dòng `SELECT` trùng tên view rồi dừng. Người có trách nhiệm cần xét các grant theo schema, role lồng nhau và các quyền liên quan khác trong phạm vi rà soát; nếu lọc mất dòng cấp rộng thì kết luận “chỉ có một view” không đáng tin. Với kết quả chia sẻ, chỉ giữ phần chứng minh hợp đồng và bất thường liên quan, không công bố metadata nhạy cảm không cần thiết.

Tài liệu SQL Platform nêu yêu cầu có điều kiện bằng trên `USER_NAME` khi tra `EFFECTIVE_PRIVILEGES`; câu mẫu giữ điều kiện này. Các phiên bản Cloud có thể có thêm cột về principal, không vì vậy mà được bỏ kiểm tra phiên bản hoặc truy vấn mọi principal. Xem [SAP HANA Platform 2.0 SPS 08: EFFECTIVE_PRIVILEGES System View](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/20a2f3ea75191014a4c1d9b0859b9917.html).

```sql
-- Mẫu A02: chỉ đối tượng công bố và danh tính tổng hợp đang được nghiệm thu.
SELECT
    "ROOT_SCHEMA_NAME", "ROOT_OBJECT_NAME", "USER_NAME",
    "SCHEMA_NAME", "OBJECT_NAME", "EFFECTIVE_FILTER",
    "STRUCTURED_PRIVILEGE_NAME", "STRUCTURED_PRIVILEGE_STATUS"
FROM "PUBLIC"."EFFECTIVE_STRUCTURED_PRIVILEGES"
WHERE "ROOT_SCHEMA_NAME" = 'LAB_REPORT'
  AND "ROOT_OBJECT_NAME" = 'CV_AR_READ_SCOPE'
  AND "USER_NAME" = 'U_LAB_CC1000';
```

View này yêu cầu điều kiện bằng trên schema gốc, đối tượng gốc và user; nó có thông tin bộ lọc cùng trạng thái áp dụng. Đây là công cụ hỗ trợ người quản trị giải thích hiệu lực, không thay thế tập ca theo chứng từ và không phải khẳng định mọi cơ chế phân quyền khác đều xuất hiện trong nó. Xem [SAP HANA Cloud: EFFECTIVE_STRUCTURED_PRIVILEGES System View](https://help.sap.com/docs/HANA_CLOUD_DATABASE_CN/1bb35593d1e54ce48b4f8ce071594d5e/d2019526d2951014b8e1af76cdd74f8e.html).

### 6.3. Cột không công bố và dữ liệu đã che

Cần phân biệt ít nhất ba trạng thái:

1. Cột không có trong hợp đồng/view công bố, ví dụ tên khách hàng trong fixture này.
2. Cột có trong hợp đồng và hiển thị giá trị theo quy tắc được phê duyệt.
3. Cột có mặt nhưng bị che hoặc biến đổi theo chính sách cụ thể của mô hình.

Bài này chỉ yêu cầu mười cột đã nêu, không cấu hình data masking. Một giá trị `NULL`, chuỗi rỗng hoặc ký tự thay thế không tự chứng minh đó là masking; có thể là dữ liệu thiếu hoặc kết quả biến đổi. Nếu hợp đồng thật có che dữ liệu, cần mô tả giá trị kỳ vọng và xác nhận cấu hình từ chủ sở hữu, không yêu cầu đọc bản không che để “so sánh cho chắc”. Các tổng và join cũng phải được nghiệm thu lại khi cách hiển thị cột ảnh hưởng đến chúng.

## 7. Mô phỏng tự chứa để hiểu tập kết quả, không phải kiểm thử phân quyền

Khối SQL sau dựng dữ liệu bằng literal và `DUMMY`; không tạo bảng, không đọc chứng từ SAP và không thiết lập quyền. Nó minh họa phép tính kỳ vọng cho user chính. Có thể giải bằng tay từ bảng, không cần chạy SQL. Nếu sử dụng một sandbox HANA đã duyệt, đây vẫn chỉ là **mô phỏng điều kiện**, không chứng minh user bị hệ thống ngăn đọc ngoài phạm vi.

```sql
WITH "FIXTURE" AS (
    SELECT 'A' AS "ID", '100' AS "CLIENT", '1000' AS "COMPANY_CODE",
           DATE'2026-11-05' AS "POSTING_DATE", 1000 AS "AMOUNT_LC", 'VND' AS "CURRENCY" FROM DUMMY
    UNION ALL SELECT 'B', '100', '1000', DATE'2026-11-05',  200, 'VND' FROM DUMMY
    UNION ALL SELECT 'C', '100', '1000', DATE'2026-11-06', -200, 'VND' FROM DUMMY
    UNION ALL SELECT 'D', '100', '1000', DATE'2026-11-10',  800, 'VND' FROM DUMMY
    UNION ALL SELECT 'E', '100', '1000', DATE'2026-11-20',  200, 'VND' FROM DUMMY
    UNION ALL SELECT 'F', '100', '2000', DATE'2026-11-08',  900, 'VND' FROM DUMMY
    UNION ALL SELECT 'G', '100', '2000', DATE'2026-11-18', 1100, 'VND' FROM DUMMY
    UNION ALL SELECT 'H', '200', '1000', DATE'2026-11-05',  700, 'VND' FROM DUMMY
    UNION ALL SELECT 'I', '100', '1000', DATE'2026-12-02',  500, 'VND' FROM DUMMY
)
SELECT "CURRENCY", COUNT(*) AS "EXPECTED_ROWS",
       SUM("AMOUNT_LC") AS "EXPECTED_AMOUNT"
FROM "FIXTURE"
WHERE "CLIENT" = '100'
  AND "COMPANY_CODE" = '1000'
  AND "POSTING_DATE" >= DATE'2026-11-01'
  AND "POSTING_DATE" <  DATE'2026-12-01'
GROUP BY "CURRENCY";
```

Kết quả tính toán: `VND / 5 / 2000`. Trong khối này, chính `WHERE` chọn client/công ty nên người chạy có thể bỏ điều kiện và thấy tất cả literal. Do đó không được chụp kết quả này rồi ghi “phân quyền HANA đã đạt”. Tập kỳ vọng giúp phát hiện sai lệch của bài kiểm thử thật; nó không tự tạo hàng rào bảo vệ.

## 8. Ma trận nghiệm thu và cách đọc sai lệch

### 8.1. Bộ ca bắt buộc của tình huống

| Mã ca | Danh tính/đường đọc | Thao tác đọc trong lab đã duyệt | Kỳ vọng | Tiêu chí không đạt |
|---|---|---|---|---|
| T00 | Đúng user chính, SQL trực tiếp | Xác nhận môi trường và danh tính | Khớp hợp đồng | Sai database hoặc danh tính |
| T01 | `U_LAB_CC1000` | Tập khóa tháng 11 không tự lọc client/công ty | Chính xác A–E | Thừa/thiếu khóa hoặc giá trị cột sai |
| T02 | Như T01 | Đếm và tổng theo nguồn/client/công ty/tiền tệ/snapshot | 5 dòng, 2000 VND, chỉ nhóm được phép | Tổng khớp nhưng sai nhóm vẫn không đạt |
| T03 | Như T01 | Đếm công ty 2000 tháng 11 | 0 | Bất kỳ dòng F/G nào hiện ra |
| T04 | Như T01 | Đếm client 200 tháng 11 | 0 | Dòng H hiện ra |
| T05 | Như T01 | Tập khóa tháng 12 | Chỉ I, 1 dòng, 500 VND | Không khớp dữ liệu/khoảng ngày đã chốt |
| T06 | `U_LAB_CC2000`, phiên riêng đã duyệt | Cùng truy vấn T01 | Chỉ F–G, 2 dòng, 2000 VND | Dùng lại session user chính hoặc sai tập khóa |
| T07 | `U_LAB_EMPTY3000`, phiên riêng đã duyệt | Cùng truy vấn T01 | Thành công, 0 dòng với phạm vi hợp lệ đã xác nhận | Bị lỗi nhưng ghi nhầm là kết quả rỗng đạt |
| T08 | `U_LAB_NO_OBJECT`, phiên riêng đã duyệt | Đọc đúng view công bố đã định trong ca thử | Từ chối đọc đối tượng | Đọc thành công hoặc dùng lỗi mạng làm bằng chứng phân quyền |

T08 là kiểm thử âm tính được chủ lab chuẩn bị riêng; không tự thử tài khoản khác hoặc đối tượng khác ngoài danh sách. Không yêu cầu câu lệnh ghi dữ liệu để kiểm chứng một hợp đồng chỉ cho đọc. Việc không có quyền sửa được rà soát qua bằng chứng phân quyền bởi người phụ trách, không bằng thử `UPDATE` rồi trông chờ rollback.

### 8.2. Ba lớp đối chiếu

Với tập khóa kỳ vọng `E` và tập khóa nhận được `R`, cần kiểm tra:

```text
Thiếu = E trừ R
Thừa  = R trừ E

Đạt về tập khóa khi Thiếu = rỗng và Thừa = rỗng.
Đạt về số liệu khi mỗi khóa hợp lệ có đúng số lần xuất hiện và đúng giá trị.
Đạt về quyền khi các ca dương/âm và bằng chứng cấu hình đều khớp hợp đồng.
```

Tập hợp đơn thuần không phát hiện lặp cùng khóa. Vì thế cần kiểm tra **số lần xuất hiện mỗi khóa** và số dòng. Không khử trùng bằng `DISTINCT` trước khi đối chiếu vì có thể che lỗi join hoặc lỗi cấp hạt dữ liệu. A và B là hai khóa khác nhau hợp lệ, không phải bản sao.

Trong fixture tháng 11 đúng phạm vi, phép tính số tiền là `1000 + 200 - 200 + 800 + 200 = 2000 VND`. Hai khoản `+200` và `-200` có thể bù nhau về tổng nhưng vẫn phải hiện diện theo khóa.

### 8.3. Các kết quả trông đúng nhưng phải bác bỏ

| Quan sát giả lập | Vì sao chưa đạt | Bằng chứng cần xem tiếp |
|---|---|---|
| Trả F, G với tổng 2000 VND | Cùng tổng nhưng sai công ty và sai toàn bộ tập khóa | T00/T01/T03, danh tính và bộ lọc có hiệu lực |
| Chỉ trả A, D, E, tổng 2000 VND | Mất B và C vốn bù tiền nhau | So khóa và số dòng; kiểm tra pipeline/điều kiện, không chỉ quyền |
| Trả A–E và H, tổng 2700 VND | Có dòng client 200 ngoài phạm vi | T04, cấu hình bảo vệ client |
| Trả A–E và I, tổng 2500 VND cho báo cáo tháng 11 | I nằm trong quyền nhưng ngoài tháng báo cáo | Điều kiện ngày, không vội sửa role |
| User không đọc được catalog nên không thấy grant nào | Thiếu quyền quan sát metadata, không chứng minh thiếu quyền dữ liệu | Bằng chứng của quản trị viên được ủy quyền |
| User không có quyền đối tượng nhận lỗi, nhưng lỗi là timeout | Chưa tới kết luận về cổng phân quyền | Chủ kết nối xác nhận lỗi, chạy lại chỉ khi được phép và an toàn |
| Chủ mô hình chạy được và thấy đủ A–I | Danh tính chủ sở hữu khác người tiêu thụ | Kiểm thử bằng danh tính và đường đọc thật của hợp đồng |
| Màn hình chỉ hiển thị 5 dòng đầu | Có thể là giới hạn hiển thị, không phải giới hạn quyền | Số đếm độc lập và kết quả không bị cắt |

## 9. Xử lý lỗi và bàn giao theo đúng lớp

Không bắt đầu từ “xin thêm quyền”. Trước tiên xác định điều gì đã được quan sát và điều gì còn chưa biết.

| Hiện tượng | Hướng phân loại ban đầu | Nơi nhận và dữ kiện tối thiểu |
|---|---|---|
| Không tạo được phiên | Kết nối/xác thực chưa xác nhận; chưa đánh giá được quyền đọc | Chủ kết nối: mã môi trường, thời điểm, thông báo đã lược bí mật |
| Danh tính thực thi khác hợp đồng | Ánh xạ tài khoản hoặc chọn nhầm connection | Chủ kết nối và người phê duyệt danh tính: kỳ vọng/quan sát |
| Không tìm thấy đối tượng theo hợp đồng | Có thể sai mapping, khác release hoặc giới hạn metadata; chưa đủ kết luận | Chủ mô hình: schema/view được cung cấp, phiên bản, đường đọc |
| Lỗi thiếu quyền khi đọc đúng đối tượng | Có thể thiếu object privilege, kiểm soát theo dòng hoặc phụ thuộc | Chủ phân quyền và chủ mô hình: mã ca, user test, đối tượng, thông báo lỗi đã lược |
| Đọc thành công nhưng thiếu dòng | Có thể do quyền, dữ liệu, join, snapshot hoặc điều kiện | Chủ dữ liệu và chủ mô hình: các khóa thiếu tổng hợp, ngữ cảnh đầy đủ |
| Có dòng ngoài phạm vi | Không đạt kiểm soát dữ liệu theo hợp đồng | Dừng sử dụng kết quả, báo chủ dữ liệu/phân quyền theo quy trình sự cố |
| Chỉ connector lệch, SQL cá nhân đúng | Hai đường truy cập/danh tính/cách lưu dữ liệu có thể khác | Chủ connector: cấu hình được duyệt, thời điểm cập nhật, mã bản trích xuất |

Một lỗi “not authorized” không chỉ ra duy nhất quyền cần cấp. Ví dụ các cơ chế lọc động có thể trả lỗi phân quyền khi phần tính bộ lọc thất bại. Người tiêu thụ không tự sửa filter procedure, không bật trace rộng, không tìm cách bỏ cơ chế bảo vệ. SAP có mô tả hành vi này trong [Examples: Securing Views Using SQL-Based Analytic Privileges](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/examples-securing-views-using-sql-based-analytic-privileges).

Nếu cần thay đổi quyền, người quản trị xử lý qua yêu cầu được phê duyệt, có phạm vi và thời hạn phù hợp. Sau thay đổi, kiểm thử lại bằng danh tính tiêu thụ và đúng các ca bắt buộc. Không chấp nhận “hết lỗi sau khi cấp rộng” là bằng chứng thiết kế quyền đúng; phải xác nhận lại cả các ca không được thấy dữ liệu. Bài không cung cấp hoặc thực thi lệnh thay đổi quyền.

### 9.1. Mẫu yêu cầu hỗ trợ không chứa bí mật

```text
Yêu cầu: AUTH-LAB-011 / ca T01
Môi trường: HANA_LAB_TEST; phiên bản: <do chủ hệ thống xác nhận>
Đối tượng: LAB_REPORT.CV_AR_READ_SCOPE
Danh tính test: U_LAB_CC1000; đường đọc: SQL trực tiếp trong lab
Snapshot: LAB_S01
Điều kiện nghiệp vụ: 2026-11-01 <= POSTING_DATE < 2026-12-01
Cột đọc: đúng danh sách hợp đồng
Kỳ vọng: A–E, 5 khóa, 2000 VND
Quan sát giả định: chỉ A, D, E; 3 khóa; 2000 VND
Thiếu: B, C; không có khóa thừa
Đề nghị: đối chiếu snapshot, điều kiện và phạm vi quyền có hiệu lực;
không đề nghị cấp toàn schema hoặc dùng user chủ sở hữu.
Bằng chứng: mã truy vấn/phiên bản mẫu và bảng khóa tổng hợp đã lược.
Không kèm mật khẩu, token, dữ liệu khách hàng hay kết quả ngoài quyền.
```

## 10. Hồ sơ bằng chứng và quyết định nghiệm thu

Một hồ sơ tốt phải cho người khác phân biệt **kỳ vọng, quan sát và kết luận** mà không cần truy cập thêm dữ liệu nhạy cảm.

| Nhóm bằng chứng | Nội dung cần ghi | Tránh ghi |
|---|---|---|
| Hợp đồng | Mã yêu cầu, chủ dữ liệu, mục đích, đối tượng/cột/phạm vi | Phạm vi tự suy đoán hoặc chưa phê duyệt |
| Ngữ cảnh | Edition/release/revision được xác nhận, môi trường, đường đọc, danh tính, thời điểm có múi giờ | Bí mật kết nối và toàn bộ session dump |
| Dữ liệu đối chứng | Snapshot, khóa kỳ vọng, quy ước dấu, tiền tệ, xác nhận hiện diện các ca ngoài phạm vi | Bảng nguồn thật ngoài quyền người nhận |
| Quyền có hiệu lực | Kết luận được quản trị viên xác nhận, đối tượng runtime, cơ chế lọc, giới hạn rà soát | Danh sách user/role toàn hệ thống không cần thiết |
| Kiểm thử | Mã ca, mẫu truy vấn, điều kiện, kỳ vọng, quan sát, số đếm/tập khóa/tổng theo tiền tệ | Ảnh tổng tiền không có ngữ cảnh |
| Quyết định | Đạt/không đạt/chưa đủ bằng chứng, ngoại lệ và nơi nhận xử lý | Tuyên bố “an toàn toàn hệ thống” từ một ca đọc |

Ví dụ kết luận **giả lập khi tất cả ca đạt**:

> Trong fixture `LAB_S01`, danh tính `U_LAB_CC1000` đọc `LAB_REPORT.CV_AR_READ_SCOPE` qua đường SQL đã định chỉ nhận A–E cho tháng 11, năm dòng với tổng 2000 VND. Hai ca công ty 2000 và client 200 trả số đếm 0; ca tháng 12 trả I như hợp đồng. Bằng chứng cấu hình và quyền có hiệu lực đã được các vai trò phụ trách xác nhận trong tình huống. Kết luận chỉ áp dụng cho phạm vi kiểm thử này; chưa có bằng chứng vận hành từ hệ thống SAP thật.

Nếu chưa có kết quả thực thi, ghi **kết quả dự kiến** và **chưa kiểm thử trên SAP**. Không thay chúng bằng từ “đã xác minh”. Nếu có thay đổi model, role, ánh xạ connector, nguồn hoặc snapshot sau khi nghiệm thu, đánh giá lại các ca chịu ảnh hưởng thay vì tái sử dụng chứng nhận cũ không điều kiện.

## Sản phẩm mẫu: hồ sơ xác minh đầu-cuối cho AUTH-LAB-011

Sản phẩm dưới đây gom hợp đồng mục 3, fixture mục 4, mẫu đọc mục 5–6 và ma trận mục 8 thành một **hồ sơ đã điền hoàn chỉnh trên giấy**. Đầu vào là đúng chín dòng A–I, snapshot `LAB_S01`, bốn danh tính tổng hợp và các giả định cấu hình đã nêu; không thêm dữ liệu hay quyền. Mọi quan sát trong hồ sơ là **quan sát mô phỏng để minh họa đầu ra**, không phải bằng chứng đã kết nối hoặc chạy SAP.

### Bản bàn giao mẫu

```json
{
  "request_id": "AUTH-LAB-011",
  "evidence_kind": "SYNTHETIC_DESK_REVIEW",
  "environment_label": "HANA_LAB_TEST",
  "runtime_version": null,
  "sap_execution_performed": false,
  "published_object": "LAB_REPORT.CV_AR_READ_SCOPE",
  "access_path": "SQL trực tiếp, giả định theo hợp đồng lab",
  "main_principal": "U_LAB_CC1000",
  "authorized_scope": {"CLIENT": "100", "COMPANY_CODE": "1000"},
  "business_period": {"from_inclusive": "2026-11-01", "to_exclusive": "2026-12-01"},
  "snapshot_id": "LAB_S01",
  "expected_labels": ["A", "B", "C", "D", "E"],
  "simulated_observed_labels": ["A", "B", "C", "D", "E"],
  "missing_keys": [],
  "extra_keys": [],
  "duplicate_business_keys": 0,
  "row_count": 5,
  "amount_by_currency": {"VND": 2000},
  "column_contract_count": 10,
  "configuration_evidence": "GIẢ ĐỊNH có xác nhận của vai trò phụ trách trong bài",
  "required_cases": ["T00", "T01", "T02", "T03", "T04", "T05", "T06", "T07", "T08"],
  "desk_review_verdict": "ĐẠT TRONG MÔ PHỎNG LAB_S01",
  "sap_operational_verdict": "CHƯA ĐỦ BẰNG CHỨNG VẬN HÀNH"
}
```

`runtime_version: null` có nghĩa **không có runtime SAP được khảo sát**, không phải bỏ qua yêu cầu phiên bản khi nghiệm thu thật. Các nhãn A–I phải được mở rộng thành khóa đầy đủ ở mục 4 khi bàn giao bằng chứng; chúng không thay thế khóa trong báo cáo vận hành. Danh sách mười cột và quy ước dấu/đơn vị vẫn là một phần của hợp đồng, không chỉ con số `10` trong JSON.

| Ca | Quan sát mô phỏng đã điền | Đối chiếu với kỳ vọng | Kết luận trong hồ sơ mẫu |
|---|---|---|---|
| T00 | Nhãn môi trường HANA_LAB_TEST; danh tính U_LAB_CC1000 theo giả định của hồ sơ | Khớp hợp đồng tổng hợp; chưa có thông tin phiên SAP thật | Đạt giả định mô phỏng, chưa xác minh danh tính runtime |
| T01 | A–E, mỗi khóa đúng một lần; đủ mười cột theo hợp đồng | Thiếu 0; thừa 0; không có cột ngoài hợp đồng | Đạt mô phỏng tập khóa/cột |
| T02 | Một nhóm S4T / 100 / 1000 / VND / LAB_S01; 5 dòng; 2000 VND | Đúng nhóm, số dòng và tiền có dấu | Đạt mô phỏng số liệu |
| T03 | Số đếm công ty 2000 là 0 đối với user chính | F/G hiện diện trong đối chứng tổng hợp nhưng không được trả cho user chính | Đạt ca âm tính mô phỏng |
| T04 | Số đếm client 200 là 0 đối với user chính | H hiện diện trong đối chứng tổng hợp nhưng không được trả cho user chính | Đạt ca âm tính mô phỏng |
| T05 | Tháng 12 chỉ có I; 1 dòng; 500 VND | I ngoài kỳ báo cáo tháng 11 nhưng vẫn trong phạm vi quyền | Đạt mô phỏng ranh giới ngày |
| T06 | Phiên giả định U_LAB_CC2000 nhận F/G; 2 dòng; 2000 VND | Khác tập khóa dù bằng tổng của user chính | Đạt mô phỏng phân tách danh tính |
| T07 | U_LAB_EMPTY3000 được giả định đọc thành công với 0 dòng | Phạm vi hợp lệ nhưng không giao với fixture | Đạt mô phỏng kết quả rỗng |
| T08 | U_LAB_NO_OBJECT được giả định bị từ chối đúng thao tác đọc view | Không ghi số dòng 0 cho một câu lệnh bị từ chối | Đạt mô phỏng cổng đối tượng |

Quyết định bàn giao: **hồ sơ logic hoàn chỉnh cho fixture**, không cấp chứng nhận phân quyền SAP thật, không cho phép đem dữ liệu thật vào dashboard. Khi có sandbox được phê duyệt, người phụ trách phải bổ sung phiên bản, thời điểm có múi giờ, xác nhận cấu hình thật và quan sát từng ca trên đúng đường đọc trước khi ra quyết định vận hành.

### Vì sao thiết kế hồ sơ như vậy?

1. **Tách hai kết luận mô phỏng/vận hành:** người đọc thấy ngay 9/9 ca trên giấy không có nghĩa đã chạy SAP. Tách trạng thái ngăn một kết quả dự kiến bị tái sử dụng làm chứng cứ nghiệm thu thật.
2. **Đối chiếu khóa và số lần xuất hiện trước tổng:** A–E và F/G đều 2000 VND, còn B/C có thể mất đồng thời mà tổng không đổi. Vì vậy hồ sơ giữ thiếu, thừa, lặp và số dòng riêng để không che sai phạm vi hoặc sai cấp hạt.
3. **Tách ngày nghiệp vụ khỏi quyền client/công ty:** T05 xác nhận I là dòng hợp lệ tháng 12; T03/T04 lại kiểm tra phần không được thấy. Nhờ vậy người xử lý không thu hẹp quyền theo ngày để che lỗi lọc báo cáo.
4. **Tách cổng đối tượng khỏi tập rỗng:** T07 và T08 có kết quả khác bản chất. Giữ trạng thái thực thi riêng giúp không ghi lỗi phân quyền hoặc lỗi kết nối thành một kết quả rỗng đạt.

**Nhánh ngoại lệ đã điền:** giả sử thay duy nhất quan sát T01 thành A, D, E và T02 thành 3 dòng, 2000 VND; giữ nguyên mọi dữ kiện khác. Khi đó `missing_keys` chứa hai khóa B/C, `extra_keys` vẫn rỗng, `row_count` bằng 3 và kết luận mô phỏng chuyển thành **KHÔNG ĐẠT** dù tổng không đổi. Hồ sơ hỗ trợ mục 9.1 là đầu ra bàn giao tương ứng: chuyển chủ dữ liệu/chủ mô hình kiểm tra snapshot, điều kiện, join và quyền có hiệu lực; không tự cấp rộng quyền. Nếu chỉ thiếu xác nhận cấu hình nhưng chưa có quan sát sai, dùng **CHƯA ĐỦ BẰNG CHỨNG**, không đánh đồng với ca thiếu B/C đã chứng minh sai.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ so 2000 VND rồi duyệt báo cáo | A–E và F/G cùng tổng nhưng sai toàn bộ phạm vi; B/C bù nhau có thể cùng bị mất | So khóa đầy đủ, số lần xuất hiện, số dòng, nhóm tiền tệ rồi mới tổng; kết quả F/G phải thiếu 5 và thừa 2 khóa |
| Tự thêm WHERE công ty 1000 rồi tuyên bố quyền đã đúng | Bộ lọc do người viết tự áp che một quyền có thể quá rộng; chưa kiểm tra hàng rào của view | Trong ca chính đã duyệt của fixture chỉ lọc kỳ; dùng T03/T04 và bằng chứng cấu hình để kiểm chứng giới hạn |
| Không thấy SELECT cấp trực tiếp nên xin cấp toàn schema | Bỏ sót quyền qua role lồng nhau; tăng quyền không cần thiết và phá nguyên tắc tối thiểu | Nhờ người phụ trách đọc bằng chứng quyền có hiệu lực cho đúng user/view; không yêu cầu cấp thêm chỉ để quan sát catalog |
| Dùng kết quả user chủ sở hữu hoặc SQL cá nhân để ký duyệt dashboard | Danh tính và đường tiêu thụ khác; technical user chung có thể không giữ phạm vi người xem | Ghi nhận danh tính/ánh xạ của chính connector, rồi đối chiếu ca dương/âm theo các vai trò đã được duyệt trên đường đó |
| Ghi ca bị từ chối hoặc timeout thành 0 dòng đạt | Không phân biệt thực thi thất bại với tập rỗng thành công; nghiệm thu nhầm cổng đối tượng | Lưu trạng thái thực thi riêng; T07 là thành công 0 dòng, T08 là bị từ chối; timeout để chưa đủ bằng chứng |
| Dùng DISTINCT hoặc gộp theo số chứng từ trước đối chiếu | Xóa dấu vết lặp hoặc gộp A/B khác dòng, làm mất cấp hạt và che sai join | Giữ khóa đủ sáu thành phần, kiểm số lần xuất hiện trước khi tổng hợp; sửa logic theo quy trình thay vì khử trùng cho đẹp |
| Tự đọc bảng nền để chứng minh F/G/H đang có thật | Vượt hợp đồng chỉ cho view; có thể chạm dữ liệu ngoài quyền | Dùng xác nhận snapshot/đối chứng đã lược từ chủ dữ liệu; nếu thiếu thì ghi chưa đủ bằng chứng, không đổi đường đọc |

## Bài thực hành

Không cần và không được tìm thêm dữ liệu thật. Làm bằng dữ kiện ở mục 3–4; ghi đáp án trước khi đọc phần tự đối chiếu.

### Bài 1. Tổng khớp có phải đủ không?

User chính chạy báo cáo tháng 11, nhận hai dòng F và G, tổng `2000 VND`. Một đồng nghiệp nói tổng giống biên bản đối chiếu nên có thể tiếp tục xây dashboard.

1. Kết luận đạt hay không đạt? Có bao nhiêu khóa thiếu và thừa?
2. Kiểm tra nào giúp phân biệt chọn nhầm connection với sai cơ chế giới hạn công ty?
3. Có nên tự thêm `COMPANY_CODE = '1000'` để xem như đã xử lý xong không?

### Bài 2. Mất dòng nhưng không mất tiền

Kết quả là A, D, E, tổng `2000 VND`. Không thấy B và C.

1. Tổng và số dòng có phù hợp kỳ vọng không?
2. Vì sao không được gộp A+B theo số chứng từ rồi coi B không cần thiết?
3. Kết quả này có chứng minh chắc chắn rằng lỗi nằm ở phân quyền không?

### Bài 3. Dòng ngoài tháng nhưng vẫn trong quyền

Ca T01 nhận A–E và I. Bộ lọc phân quyền do quản trị viên cung cấp vẫn đúng client `100`, công ty `1000`.

1. Số dòng và tổng quan sát là bao nhiêu?
2. Dòng I vi phạm quyền dữ liệu hay vi phạm điều kiện báo cáo tháng 11?
3. Cần kiểm tra gì trước khi đề nghị sửa quyền?

### Bài 4. Hai kiểu “không thấy dữ liệu”

`U_LAB_EMPTY3000` chạy thành công với 0 dòng. `U_LAB_NO_OBJECT` nhận thông báo bị từ chối đọc view, không có tập kết quả. Chủ dữ liệu xác nhận fixture đúng `LAB_S01`.

1. Có được ghi cả hai ca là “trả 0 dòng” không?
2. Vì sao ca đầu không chứng minh fixture không có dữ liệu ở công ty khác?
3. Vì sao tài khoản không có quyền đối tượng không thay thế được ca âm tính theo dòng của user chính?

### Bài 5. Kiểm tra role và đường đọc

Grant trực tiếp cho user chính không có `SELECT`. Bản xác nhận của quản trị viên cho thấy role lồng nhau cấp `SELECT` cho view. SQL cá nhân cho A–E nhưng dashboard dùng `TECH_REPORT` chung và chưa có bằng chứng ánh xạ phạm vi người xem.

1. Có đủ căn cứ kết luận user chính thiếu `SELECT` không?
2. Có đủ căn cứ chứng nhận dashboard phân quyền đúng không?
3. Nêu đúng hai nhóm bằng chứng cần bổ sung, không xin cấp thêm quyền cho người học.

<details>
<summary>Đáp án gợi ý cho Bài 1–5</summary>

**Bài 1:** Không đạt. Thiếu năm khóa A–E; thừa hai khóa F–G. Trước hết so mã môi trường và danh tính thực thi của T00 với hợp đồng, sau đó đối chiếu cấu hình và quyền có hiệu lực ở đúng view runtime. Không sửa bằng bộ lọc công ty do người viết truy vấn tự thêm rồi tuyên bố hàng rào quyền đã đúng. Phải sửa nguyên nhân theo quy trình và chạy lại cả ca dương/âm đã duyệt.

**Bài 2:** Tổng đúng `2000 VND` nhưng chỉ ba dòng thay vì năm. Hai khoản B `+200` và C `-200` bù nhau nên tổng không lộ thiếu. A/B khác `LINE_ITEM`, là hai khóa hợp lệ; gộp theo số chứng từ làm mất cấp hạt cần kiểm tra. Chưa đủ căn cứ khẳng định lỗi quyền: cần kiểm tra snapshot, logic view/join, điều kiện và phạm vi có hiệu lực.

**Bài 3:** Sáu dòng, `2500 VND`. I được phép đọc theo hợp đồng nhưng ngoài tháng 11, nên kết quả báo cáo không đạt điều kiện ngày. Đối chiếu khoảng nửa mở, kiểu ngày, điều kiện thực sự được gửi và đường lấy dữ liệu; không tự thu hẹp role theo ngày để che lỗi truy vấn.

**Bài 4:** Không. Ca đầu là thực thi thành công có tập kết quả rỗng, ca sau là bị từ chối. Phạm vi hợp lệ của tài khoản công ty 3000 không trùng dữ liệu fixture nhưng các công ty khác vẫn có dữ liệu theo đối chứng. Không có quyền đối tượng chứng minh cổng đối tượng, không chứng minh một user đã đọc được view bị chặn đúng theo client/công ty.

**Bài 5:** Không, vì quyền có thể đến từ role lồng nhau. Chưa chứng nhận dashboard, vì đường sử dụng và danh tính khác SQL cá nhân. Cần bổ sung: (i) bằng chứng danh tính/ánh xạ và cơ chế giới hạn của chính kết nối dashboard được chủ kết nối, chủ mô hình xác nhận; (ii) kết quả ca dương/âm và tập khóa theo fixture chạy qua đúng đường dashboard bằng các vai trò người xem đã duyệt. Không cấp `CATALOG READ` cho người học để thay thế trách nhiệm này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `SELECT` thành công không đủ chứng minh phạm vi đọc đúng?
2. Ca chính có nên tự lọc công ty được phép trước khi kiểm tra hàng rào phân quyền không?
3. Khóa chứng từ của bài gồm những gì, và cặp A/H cho thấy rủi ro nào?
4. `GRANTED_PRIVILEGES` rỗng đối với một quyền trực tiếp có đồng nghĩa quyền đó không có hiệu lực không?
5. Người không nhìn thấy catalog có thể tuyên bố chắc chắn user không có quyền không?
6. Hai nhóm cùng tổng 2000 VND có nhất thiết là cùng tập dữ liệu không?
7. Kết quả SQL của user cá nhân có tự chứng nhận một dashboard dùng technical user chung không?
8. Khi thấy một dòng ngoài hợp đồng, bước đầu tiên là gì?
9. Khối CTE fixture ở mục 7 kiểm chứng điều gì và không kiểm chứng điều gì?
10. Cần ghi gì khi chưa có một lần chạy thật trên SAP?

<details>
<summary>Đáp án cho Câu 1–10 tự kiểm tra</summary>

1. Nó chỉ cho thấy một thao tác đọc thành công trong ngữ cảnh đó; chưa chứng minh danh tính, tập dòng/cột và các phủ định đúng hợp đồng.
2. Không trong ca chính được thiết kế để kiểm chứng quyền của fixture; chỉ giữ điều kiện nghiệp vụ tháng và để hàng rào đã cấu hình tự giới hạn. Ca âm tính chỉ dùng giá trị đã biết và được duyệt.
3. Nguồn, client, công ty, năm tài chính, số chứng từ, số dòng. A/H trùng số chứng từ và dòng nhưng khác client; khóa thiếu client có thể ghép nhầm phạm vi.
4. Không, role lồng nhau có thể cung cấp quyền; cần bằng chứng có hiệu lực từ người có thẩm quyền.
5. Không, cần ghi giới hạn quan sát và lấy bằng chứng quản trị phù hợp, không tự xin quyền rộng.
6. Không. A–E và F–G cùng tổng nhưng khác số dòng, công ty và toàn bộ tập khóa.
7. Không, cần kiểm chứng danh tính/cơ chế và kết quả trên đúng đường tiêu thụ.
8. Dừng sử dụng/chia sẻ kết quả, ghi metadata tối thiểu đã lược và báo chủ dữ liệu/phân quyền theo quy trình; không đọc thêm để thăm dò.
9. Nó mô phỏng phép tính kỳ vọng trên literal; không tạo quyền và không chứng minh HANA ngăn user đọc ngoài phạm vi.
10. Ghi rõ kết quả dự kiến, fixture tổng hợp và chưa kiểm thử trên SAP; không dùng từ “đã xác minh” cho quan sát chưa có.

</details>

## Checklist nghiệm thu

- [ ] Đã chốt đúng sản phẩm, môi trường, phiên bản và đường truy cập được hỗ trợ.
- [ ] Có hợp đồng rõ danh tính, đối tượng runtime, cột, phạm vi, mục đích và người nhận bằng chứng.
- [ ] Danh tính của đường đọc thực tế khớp hợp đồng; không dùng tài khoản chủ sở hữu thay user tiêu thụ.
- [ ] Có xác nhận object privilege và cơ chế giới hạn dữ liệu có hiệu lực từ người phụ trách.
- [ ] Không coi role có tên phù hợp hoặc một grant trực tiếp là toàn bộ bức tranh quyền.
- [ ] Snapshot đối chứng độc lập có cả dòng phải thấy và dòng ngoài phạm vi đã biết.
- [ ] Đã đối chiếu đầy đủ khóa và số lần xuất hiện, không chỉ tổng tiền hay vài dòng đầu.
- [ ] Đã giữ quy ước dấu, đơn vị tiền và khoảng ngày nhất quán.
- [ ] Đã tách lọc nghiệp vụ khỏi hàng rào quyền; không dùng bộ lọc tự thêm để che quyền dư.
- [ ] Ca rỗng, ca bị từ chối và ca không kết nối được được ghi nhận khác nhau.
- [ ] Không tăng quyền, đọc bảng nền, dò đối tượng hoặc thử ghi dữ liệu để giải quyết lỗi đọc.
- [ ] Bằng chứng không chứa bí mật hay dữ liệu ngoài quyền của người nhận.
- [ ] Kết luận nêu đúng phần đã kiểm thử và phần còn thiếu; chưa chạy thật thì nói rõ.

**Điểm chốt:** xác minh quyền HANA cho phân tích là chứng minh một quan hệ có giới hạn giữa **danh tính, đối tượng, tập dữ liệu và mục đích sử dụng**. Cần cả bằng chứng cấu hình lẫn hành vi trên fixture có đối chứng. Khớp một tổng tiền, mở được một view hoặc hết thông báo lỗi đều chưa đủ.

## Tài liệu tham khảo

Các liên kết dưới đây dùng để kiểm tra khái niệm và hành vi của SAP. Khi vận dụng vào hệ thống thật, chọn đúng sản phẩm/release trên SAP Help Portal; không lấy ví dụ quản trị trong tài liệu làm sự cho phép tự thay đổi hệ thống. Phần bài tập, số liệu, hợp đồng, tên user/view và quyết định giả lập là thiết kế riêng của bài, không phải kết quả SAP đã công bố.

1. [SAP HANA Cloud, SAP HANA Database Security Guide — Privileges](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-security-guide/privileges): phân loại system/object/analytic privileges và quyền qua role.
2. [SAP HANA Cloud, Modeling Guide for SAP Business Application Studio — Create Analytic Privileges](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-business-application-studio/fae191a207674f8bb7b91c37886717ad.html): điều kiện cấu hình kiểm tra quyền cho calculation view và các kiểu giới hạn.
3. [SAP HANA Cloud, Security Guide — System Views for Verifying Users' Authorization](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-security-guide/system-views-for-verifying-users-authorization?locale=en-US): phân biệt grant trực tiếp/hiệu lực và trách nhiệm tra cứu catalog.
4. [SAP HANA Platform 2.0 SPS 08, SQL Reference — EFFECTIVE_PRIVILEGES System View](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/20a2f3ea75191014a4c1d9b0859b9917.html): các cột bằng chứng quyền và điều kiện truy vấn user xác định.
5. [SAP HANA Cloud, SQL Reference — EFFECTIVE_STRUCTURED_PRIVILEGES System View](https://help.sap.com/docs/HANA_CLOUD_DATABASE_CN/1bb35593d1e54ce48b4f8ce071594d5e/d2019526d2951014b8e1af76cdd74f8e.html): bộ lọc có hiệu lực, trạng thái và điều kiện tra cứu đối tượng/user.
6. [SAP HANA Platform 2.0 SPS 08, SQL Reference — CURRENT_USER](https://help.sap.com/doc/9b40bf74f8644b898fb07dabdd2a36ad/2.0.08/en-US/SAP_HANA_SQL_Reference_Guide_en.pdf#page=175): ngữ cảnh câu lệnh, `SESSION_USER` và ảnh hưởng của `SQL SECURITY`.
7. [SAP HANA Cloud, Modeling Guide — Examples: Securing Views Using SQL-Based Analytic Privileges](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/examples-securing-views-using-sql-based-analytic-privileges): quan hệ giữa quyền đọc, analytic privilege và lỗi cơ chế tính bộ lọc động.
8. [SAP ABAP Cloud — Accessing ABAP-Managed Data from System-External Consumers](https://help.sap.com/docs/ABAP_Cloud/eede1416d18c436e8810eaaeb20c38ae/0f8c90ee3ce2440a9e2ee7201ad31e26.html?version=sap_btp): ranh giới đường đọc và lý do không thay giao diện công bố bằng truy cập SQL trực tiếp vào dữ liệu ABAP.
