# Tạo bộ chứng từ mẫu để kiểm tra công thức chỉ tiêu

> Một công thức chỉ đáng tin khi bộ chứng từ mẫu buộc các cách tính sai phải cho ra kết quả khác với cách tính đúng. Hãy chuẩn bị dữ liệu đầu vào, phạm vi, kết quả kỳ vọng và bằng chứng truy về từng dòng độc lập với công thức đang được kiểm tra; tổng tiền đúng một lần chưa chứng minh bộ kiểm thử đủ sức phát hiện lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển định nghĩa một chỉ tiêu thành các điều kiện cần kiểm chứng bằng chứng từ cụ thể.
- Thiết kế bộ dữ liệu nhỏ có khóa, trạng thái, ngày, tiền tệ và quan hệ gốc–đảo–điều chỉnh rõ ràng.
- Tính bảng kết quả kỳ vọng độc lập tại cấp dòng, công ty, kỳ và tổng phạm vi.
- Chọn các ca biến đổi bắt được sai dấu, sai bộ lọc, nhân bản do join và nhận lại cùng dữ liệu.
- Bàn giao bộ mẫu có phiên bản, quy tắc sử dụng và tiêu chí chấp nhận cho CDS, Datasphere, BW/4HANA hoặc SAC.

## 1. Bộ mẫu phải chứng minh điều gì?

Một bộ chứng từ mẫu không phải ảnh chụp ngẫu nhiên mười dòng đầu tiên trong báo cáo. Nó là một **hồ sơ kiểm chứng có chủ đích**: mỗi dòng hoặc nhóm dòng được chọn để phân biệt ít nhất một giả thuyết đúng/sai về công thức.

Ví dụ, câu “doanh thu bằng tổng giá trị thuần” còn bỏ ngỏ nhiều điều:

| Câu hỏi phải chốt | Một lỗi bộ mẫu cần phát hiện |
|---|---|
| Doanh thu theo hóa đơn hay theo hạch toán FI? | Cộng cả Billing và FI của cùng nghiệp vụ |
| Chọn ngày nào để vào kỳ? | Dùng ngày chứng từ thay ngày hạch toán |
| Trạng thái nào đủ điều kiện? | Đưa chứng từ parked vào actual đã ghi sổ |
| Dấu được chuẩn hóa tại lớp nào? | Dùng `ABS` rồi biến hoàn trả thành doanh thu tăng |
| Một dòng có khóa nào? | Mất một hóa đơn hợp lệ khi cùng số ở hai công ty |
| Chứng từ đảo được xử lý thế nào? | Bỏ dòng đảo nhưng vẫn giữ dòng gốc |
| Có thể cộng theo tiền tệ không? | Cộng VND với USD rồi gắn nhãn VND |
| Đầu ra tổng hợp có còn đúng sau join không? | Một dòng fact khớp hai tên master, làm số tiền tăng đôi |
| Tỷ lệ tổng được tính từ đâu? | Lấy trung bình tỷ lệ của hai công ty có mẫu số khác nhau |

Bộ mẫu phải đi cùng **hợp đồng chỉ tiêu**. Nếu người nghiệp vụ chưa chốt phạm vi hoặc quy tắc, dữ liệu không tự giải quyết được bất đồng. Ghi rõ mục chưa quyết định, không chọn một cách tính tiện cho SQL rồi coi đó là đáp án chính thức.

Ba loại kết quả phải tách biệt:

1. **Đúng về tính toán:** cùng đầu vào, cùng quy tắc, nhận đúng số kỳ vọng.
2. **Đúng về dữ liệu:** đủ và đúng các khóa, trạng thái, dòng điều chỉnh trong phạm vi đã chốt.
3. **Đúng về khai thác:** người dùng nhận đúng số trong đúng quyền, đơn vị, bộ lọc và thời điểm công bố.

Một test công thức vượt qua loại thứ nhất chưa chứng minh kết nối đã nhận đủ dữ liệu hoặc quyền truy cập được cấu hình đúng.

## 2. Bắt đầu bằng hồ sơ chỉ tiêu và ma trận lỗi

### 2.1. Định nghĩa mẫu trước khi chọn chứng từ

Trong bài này, ta kiểm tra chỉ tiêu giả định `REV_POSTED_NET_V1`: **doanh thu thuần đã hạch toán theo ngày hạch toán**.

| Thành phần | Quy tắc của bài |
|---|---|
| Nguồn chuẩn | Các dòng FI đã posted thuộc phạm vi hệ thống mẫu; Billing dùng để giải thích quan hệ, không cộng thêm lần nữa |
| Phạm vi | Hệ nguồn `S4_TEST`, client `100`, ledger `0L`, công ty A và B, năm tài chính 2026 |
| Cấp chi tiết | Một dòng sổ cái trong một chứng từ; khóa gồm nguồn, client, ledger, công ty, năm, số chứng từ, số dòng phù hợp mô hình nguồn |
| Chọn tài khoản | Chỉ dòng phân loại `REV`; dòng `AR` là đối ứng để kiểm tra cân bằng, không phải doanh thu |
| Quy ước chuẩn hóa | Trong fixture, `fi_amount` có Nợ dương/Có âm; `revenue = -fi_amount` đối với dòng `REV` |
| Kỳ tháng 11 | Ngày hạch toán từ 2026-11-01 đến 2026-11-30, theo lịch năm dương của tình huống |
| Trạng thái | Chỉ `POSTED`; parked và Billing chưa chuyển FI có kết quả kiểm tra riêng |
| Chứng từ đảo | Giữ cả gốc và đảo nếu từng dòng thuộc kỳ; không loại cơ học theo cờ “đã đảo” |
| Tiền tệ | Cơ sở chính toàn bộ VND, bảng đọc dùng đơn vị triệu VND; kiểm tra đa tiền tệ là ca mở rộng độc lập |
| Thuế và phạm vi chi phí | Bỏ qua thuế, giá vốn và giảm trừ khác để cô lập công thức; không tuyên bố đây là báo cáo lợi nhuận hoặc mẫu hạch toán triển khai |

Tên `REV`, `AR`, mã A/B và `fi_amount` là trường chuẩn hóa của **bộ mẫu học tập**, không phải tên trường, mã tài khoản hay quy ước dấu bắt buộc của mọi API SAP. Khi lấy dữ liệu thật, phải ghi mapping từ trường nguồn và xác minh quy ước dấu của chính API/CDS đang dùng. Không đảo dấu một lần nữa nếu nguồn đã cung cấp measure doanh thu dương.

SAP có các đối tượng journal item và API với bộ trường định danh khác nhau; chẳng hạn tài liệu [Operational Journal Entry Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/efabeff3bf8b4066ac03f0965d0a9327.html) mô tả công ty, năm, số chứng từ và dòng posting view, còn mô hình sổ cái có thể cần ledger và dòng sổ cái. Dùng đúng grain của nguồn thay vì áp một khóa viết tắt cho mọi đối tượng. Xem tài liệu nguồn ở cuối bài.

### 2.2. Dòng nào được đưa vào vì lý do gì?

Trước khi nhập số, lập bảng mục đích. Đây là cách tránh bộ mẫu nhiều nhưng không có sức phân biệt.

| Nhóm kiểm chứng | Dữ kiện cần có tối thiểu | Nếu thiếu thì lỗi nào có thể lọt? |
|---|---|---|
| Dấu bình thường | Một dòng doanh thu Có và dòng phải thu Nợ | Cộng mọi tài khoản rồi nhận tổng 0 |
| Đảo/ghi lại | Gốc, đảo cùng kỳ và chứng từ thay thế | Giữ gốc + thay thế nhưng mất đảo |
| Giảm doanh thu | Một credit memo đã posted | Đổi mọi số thành dương |
| Phạm vi tổ chức | Hai công ty có tổng khác nhau; cố ý trùng số chứng từ | Khóa thiếu công ty, hoặc sai phân bổ nhưng đúng tổng |
| Ranh giới kỳ | Ngày chứng từ khác ngày hạch toán ở biên tháng | Cột ngày sai nhưng mẫu toàn ngày giống nhau |
| Trạng thái | Parked và Billing chưa có FI, tách khỏi posted | Cộng tất cả giấy tờ có giá trị tiền |
| Quan hệ master | Một fact có thể khớp hai tên nếu thiếu điều kiện ngôn ngữ | Join sai mà số dòng mẫu vẫn một-một |
| Nhận lại | Gửi lại đúng một khóa và cùng nội dung | Append lần hai rồi vẫn báo nạp thành công |
| Tỷ lệ | Hai công ty có kế hoạch khác nhau | Trung bình tỷ lệ trùng đáp án đúng do mẫu số bằng nhau |

Không cần nhét mọi lỗi vào cùng một tập đầu vào. Có một **baseline bất biến**, sau đó mỗi ca mở rộng thay đúng một yếu tố; kết quả kỳ vọng của ca đó được tính riêng.

## 3. Cấu trúc bộ bàn giao: không chỉ một tệp số liệu

Một bộ mẫu tái sử dụng nên chứa năm phần có liên hệ với nhau. Đây là cấu trúc đề xuất, không phải một định dạng import của SAP.

| Phần | Nội dung tối thiểu | Ai xác nhận chính |
|---|---|---|
| Hợp đồng | Mã chỉ tiêu, phiên bản, grain, điều kiện chọn, dấu, ngày, tiền tệ | Chủ chỉ tiêu và người hiểu nguồn |
| Dữ liệu | Header/dòng, quan hệ, danh mục phụ trợ, dữ liệu loại trừ | Người phụ trách nguồn, nhóm dữ liệu |
| Kết quả kỳ vọng | Danh sách khóa được chọn, số dòng, số tiền theo các chiều | Người tính độc lập, chủ chỉ tiêu |
| Kịch bản | Baseline, thay đổi từng ca, thao tác kiểm tra, kết quả đạt/không đạt | Nhóm kiểm thử và người vận hành |
| Bằng chứng | Phiên bản dữ liệu/công thức, cutoff, câu truy vấn, kết quả thực tế, chênh lệch | Người thực hiện, người duyệt kết quả |

Ví dụ hồ sơ mô tả:

```yaml
fixture_id: REV_FIXTURE_01
fixture_version: "1.0"
metric_id: REV_POSTED_NET_V1
data_kind: synthetic
source_scope:
  logical_system: S4_TEST
  client: "100"
  ledger: "0L"
  company_codes: [A, B]
  fiscal_year: "2026"
baseline:
  currency: VND
  display_scale: 1000000
  posted_documents: 7
  posted_journal_lines: 14
  november_revenue_lines: 6
  november_revenue_vnd: 215000000
  november_company_a_vnd: 135000000
  november_company_b_vnd: 80000000
  december_revenue_vnd: -5000000
  all_periods_revenue_vnd: 210000000
acceptance:
  key_set_must_match: true
  signed_amount_difference_vnd: 0
  replay_must_not_add_current_rows: true
  independent_expected_result_review: required
```

`source_scope` là nhãn ngữ cảnh giả định. Nó không xác nhận đã có kết nối đến hệ thống SAP. Các mã, người dùng và số tiền trong bài là dữ liệu tổng hợp để học; không gửi payload này vào API tạo bút toán, không hạch toán thử trên production.

## 4. Sản phẩm mẫu: bộ chứng từ có thể tính tay và truy lại

### 4.1. Header và quan hệ của bảy chứng từ đã posted

Tất cả đều thuộc `S4_TEST/100/0L`, năm tài chính 2026. Số tiền đọc trong bảng là **triệu VND**. Số chứng từ được giữ dạng chuỗi để không mất số 0 đầu.

| Nhãn fixture | Công ty | Số chứng từ FI | Ngày chứng từ | Ngày hạch toán | Vai trò trong bộ mẫu |
|---|---|---|---|---|---|
| D1 | A | `0000000001` | 2026-11-30 | 2026-11-30 | Hóa đơn 100 |
| D2 | A | `0000000002` | 2026-11-30 | 2026-11-30 | Hóa đơn 50 bị sai |
| D3 | A | `0000000003` | 2026-11-30 | 2026-11-30 | Đảo đúng D2, giá trị 50 |
| D4 | A | `0000000004` | 2026-11-30 | 2026-11-30 | Hóa đơn thay thế 45 |
| D5 | A | `0000000005` | 2026-11-30 | 2026-11-30 | Credit memo 10 |
| D6 | B | `0000000001` | 2026-11-30 | 2026-11-30 | Hóa đơn độc lập 80 |
| D7 | A | `0000000006` | 2026-11-30 | 2026-12-01 | Credit memo 5 liên quan D1, vào kỳ tháng 12 |

`D1` và `D6` cố ý có cùng số chứng từ nhưng khác công ty. Chúng là hai chứng từ hợp lệ, không phải hai bản giao của cùng một đối tượng. `D1`–`D7` chỉ là nhãn thuận tiện trong tài liệu, không thay cho khóa nguồn đầy đủ.

Bảng quan hệ là một bảng riêng:

| Từ | Đến | Loại quan hệ của tình huống | Ý nghĩa đối với phép tính |
|---|---|---|---|
| D3 | D2 | `REVERSES` | Dòng D3 đã posted bù đúng D2; vẫn giữ cả hai trong phạm vi cùng kỳ |
| D4 | D2 | `REPLACES_AFTER_REVERSAL` | Giải thích chứng từ mới, không phải phép xóa D2 tự động |
| D5 | D1 | `CREDIT_ADJUSTS` | Giảm thêm 10, không thay thế toàn bộ hóa đơn 100 |
| D7 | D1 | `CREDIT_ADJUSTS` | Giảm 5 ở kỳ hạch toán tháng 12 |

Các quan hệ trên là ngữ nghĩa fixture. Với chứng từ thật, cần lấy reference/document flow phù hợp từng đối tượng; không suy quan hệ chỉ từ số tiền đối dấu hoặc khách hàng giống nhau. Không join bảng quan hệ vào fact rồi cộng tiền theo số cạnh: một chứng từ có nhiều quan hệ vẫn không được nhân số tiền.

### 4.2. Mười bốn dòng kế toán chuẩn hóa

Mỗi chứng từ có hai dòng để cô lập cơ chế kiểm chứng. Trong ví dụ thật có thuế, nhiều mặt hàng hoặc nhiều phân bổ, số dòng có thể khác; đó phải là bộ mở rộng có kỳ vọng riêng.

| Chứng từ | Dòng | Nhóm | `fi_amount` | Đóng góp doanh thu |
|---|---|---|---:|---:|
| D1 | `001` | AR | +100 | Không chọn |
| D1 | `002` | REV | −100 | +100 |
| D2 | `001` | AR | +50 | Không chọn |
| D2 | `002` | REV | −50 | +50 |
| D3 | `001` | AR | −50 | Không chọn |
| D3 | `002` | REV | +50 | −50 |
| D4 | `001` | AR | +45 | Không chọn |
| D4 | `002` | REV | −45 | +45 |
| D5 | `001` | AR | −10 | Không chọn |
| D5 | `002` | REV | +10 | −10 |
| D6 | `001` | AR | +80 | Không chọn |
| D6 | `002` | REV | −80 | +80 |
| D7 | `001` | AR | −5 | Không chọn |
| D7 | `002` | REV | +5 | −5 |

Hai kiểm soát khác nhau đều phải đúng:

- Mỗi chứng từ có tổng `fi_amount = 0` trong phạm vi hai dòng của tình huống.
- Chỉ tiêu doanh thu lấy đúng các dòng `REV` rồi đổi dấu theo hợp đồng; không dùng tổng của toàn bộ nhật ký.

Một lần nạp trùng **cả hai dòng** vẫn có thể giữ tổng nhật ký bằng 0. Vì vậy, cân bằng kế toán là điều kiện hữu ích nhưng không thay thế kiểm tra tập khóa và doanh thu.

### 4.3. Kết quả kỳ vọng tính độc lập

Tính trên bảng giấy hoặc bảng kiểm độc lập trước khi đưa công thức sản phẩm vào chạy:

```text
Tháng 11, A = 100 + 50 − 50 + 45 − 10 = 135 triệu VND
Tháng 11, B = 80 triệu VND
Tháng 11, tổng = 135 + 80 = 215 triệu VND

Tháng 12, A = −5 triệu VND; B = 0
Hai tháng, tổng = 215 − 5 = 210 triệu VND
```

Bảng kiểm soát đầy đủ hơn một ô tổng:

| Phạm vi | Chứng từ posted | Dòng FI | Dòng REV được chọn | Tổng `fi_amount` toàn bộ FI | Doanh thu |
|---|---:|---:|---:|---:|---:|
| Tháng 11, A | 5 | 10 | 5 | 0 | 135 |
| Tháng 11, B | 1 | 2 | 1 | 0 | 80 |
| Tháng 11, A+B | 6 | 12 | 6 | 0 | 215 |
| Tháng 12, A | 1 | 2 | 1 | 0 | −5 |
| Tháng 12, B | 0 | 0 | 0 | 0 | 0 |
| Hai tháng, A+B | 7 | 14 | 7 | 0 | 210 |

Số 0 của B tháng 12 là **giá trị kỳ vọng trong tập dữ liệu hoàn chỉnh đã biết**, không phải lý do để biến một phạm vi chưa nạp xong thành số 0. Nếu sản phẩm không hiển thị dòng rỗng, bộ kiểm chứng có thể biểu diễn B tháng 12 là “không có dòng, doanh thu chuẩn hóa 0”; quy tắc đó phải ghi trước.

Tập khóa kỳ vọng tháng 11 cũng phải được lưu: `D1/002` đến `D6/002` kèm khóa nguồn đầy đủ. Không nhận kết quả A=140, B=75 chỉ vì tổng vẫn 215.

### 4.4. Một truy vấn minh họa có thể tự đối chiếu

SQL dưới đây chỉ dựng fixture trong CTE và đọc kết quả. Nó dùng cú pháp `VALUES`/`UNION ALL` phổ biến để minh họa, **không phải CDS, không phải cấu hình Datasphere/BW và không ghi bút toán**. `source/client/ledger/year/status` được giữ cố định theo hợp đồng, nên phần dữ liệu rút gọn không lặp lại chúng ở từng dòng.

```sql
WITH journal(company, doc, item, posting_date, account_group, fi_amount) AS (
  VALUES
  ('A','0000000001','001','2026-11-30','AR', 100),
  ('A','0000000001','002','2026-11-30','REV',-100),
  ('A','0000000002','001','2026-11-30','AR',  50),
  ('A','0000000002','002','2026-11-30','REV', -50),
  ('A','0000000003','001','2026-11-30','AR', -50),
  ('A','0000000003','002','2026-11-30','REV',  50),
  ('A','0000000004','001','2026-11-30','AR',  45),
  ('A','0000000004','002','2026-11-30','REV', -45),
  ('A','0000000005','001','2026-11-30','AR', -10),
  ('A','0000000005','002','2026-11-30','REV',  10),
  ('B','0000000001','001','2026-11-30','AR',  80),
  ('B','0000000001','002','2026-11-30','REV', -80),
  ('A','0000000006','001','2026-12-01','AR',  -5),
  ('A','0000000006','002','2026-12-01','REV',  5)
), selected AS (
  SELECT company, doc, item, -fi_amount AS revenue
  FROM journal
  WHERE account_group = 'REV'
    AND posting_date >= '2026-11-01'
    AND posting_date <  '2026-12-01'
), result AS (
  SELECT company AS scope, COUNT(*) AS revenue_lines,
         SUM(revenue) AS revenue_million_vnd
  FROM selected
  GROUP BY company
  UNION ALL
  SELECT 'TOTAL', COUNT(*), SUM(revenue)
  FROM selected
)
SELECT scope, revenue_lines, revenue_million_vnd
FROM result
ORDER BY scope;
```

Kết quả phải là A/5/135, B/1/80, TOTAL/6/215. Khi chuyển sang hệ quản trị thực tế, điều chỉnh cú pháp và kiểu dữ liệu theo công cụ; dùng số thập phân hoặc số nguyên VND phù hợp, không dựa vào số thực nhị phân để nghiệm thu chênh lệch tiền. Bộ `expected` được phê duyệt vẫn là bảng ở mục 4.3, không được sinh lại bằng chính truy vấn trên rồi tự so với nó.

### 4.5. Ba quyết định thiết kế và một nhánh biên

**Giữ gốc, đảo và thay thế cùng nhau.** Nếu bộ mẫu chỉ chứa trạng thái hóa đơn cuối cùng, một công thức bỏ mất đảo có thể không lộ. D2/D3/D4 chứng minh cả sự đầy đủ và cách xử lý dấu, thay vì chỉ cho một số ròng 45.

**Tạo hai công ty và cố ý trùng số.** D1/D6 bắt được khóa không đủ và kiểm soát phân bổ. Một tổng đúng không cho phép bù sai A với sai B; phép so phải có tầng công ty.

**Dùng ngày chứng từ khác ngày hạch toán tại đúng biên tháng.** Nếu mọi ngày đều giống nhau, công thức dùng sai cột ngày vẫn qua. D7 làm tháng 11 theo posting date là 215 nhưng theo document date thành 210, dù tổng hai tháng không đổi.

**Nhánh biên: D7 đến sau bản công bố.** Giả sử bản tháng 11 đã chốt theo posting date và không có dòng thiếu trong phạm vi đã xác nhận. Khi nhận D7 có posting date 01/12, tháng 11 vẫn 215; tháng 12 xuất hiện −5. Không “sửa cho khớp doanh thu cuối cùng của hóa đơn” bằng cách kéo −5 về tháng 11. Nếu nghiệp vụ yêu cầu một góc nhìn theo ngày hóa đơn hoặc giá trị cuối cùng sau điều chỉnh, đó là chỉ tiêu/góc nhìn khác có hợp đồng và expected riêng.

## 5. Thêm các ca âm tính theo từng biến đổi độc lập

Mỗi hàng dưới đây bắt đầu lại từ baseline. Không cộng dồn các biến đổi, không dùng kết quả sai của hàng trước làm đầu vào hàng sau.

| Mã ca | Biến đổi hoặc công thức cố tình sai | Kỳ vọng để phát hiện lỗi |
|---|---|---|
| T-SIGN | Dùng trị tuyệt đối cho tất cả dòng REV tháng 11 | Sai thành 335 thay vì 215; hoàn trả/đảo bị đổi thành tăng doanh thu |
| T-REVERSAL | Bỏ cả hai dòng D3, vẫn giữ D2/D4 | Doanh thu tháng 11 sai thành 265; nhật ký của các chứng từ còn lại vẫn cân bằng |
| T-REPLAY | Nhận lại đúng hai dòng D4, cùng khóa và cùng nội dung | Dữ liệu hiện hành vẫn 14 dòng toàn kỳ, tháng 11 vẫn 215; append sai làm doanh thu thành 260 |
| T-KEY | Khử trùng chỉ bằng số chứng từ và dòng, bỏ công ty | D6 có thể bị mất hoặc xung đột; kiểm tập khóa phải báo lỗi, không nhận 135 thay cho 215 |
| T-ORG | Map sai cột công ty để phân nhóm của D6 từ B sang A, giữ nguyên khóa nguồn và tiền | Tổng vẫn 215, A/B sai thành 215/0; đối soát công ty phải FAIL |
| T-DATE | Dùng document date cho chỉ tiêu đang cam kết posting date | Tháng 11 sai thành 210; tổng hai tháng vẫn 210 nên kiểm tổng xuyên kỳ không bắt được |
| T-JOIN | Chỉ riêng dòng REV của D1 khớp hai tên do thiếu điều kiện ngôn ngữ | 6 dòng doanh thu thành 7, tiền tháng 11 thành 315; giữ đúng 6 khóa không đủ nếu mỗi khóa lặp nhiều lần |
| T-STATUS | Thêm ứng viên parked 30 vào actual | Sai thành 245; ứng viên phải ở kết quả loại trừ, không sửa expected doanh thu |

Parked 30 và Billing chưa chuyển FI 12 là **hai ứng viên phụ trợ**, không nằm trong bảy chứng từ posted. Có thể ghi riêng:

| Ứng viên | Giá trị dự kiến | Kỳ vọng cho actual đã posted | Kỳ vọng khác |
|---|---:|---|---|
| P1: FI parked của A | 30 | Không cộng vào 215 | Hiện riêng trong danh sách chờ nếu yêu cầu |
| B1: Billing của B chưa có FI | 12 | Không cộng vào 215 | Ghi rõ chờ chuyển FI/chưa có bằng chứng posted |

Trong SAP, parked không tương đương posted; tài liệu [Park Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/3c6ed253913e4608e10000000a174cb4.html) mô tả việc parking không cập nhật transaction figures theo cách posting. Tuy nhiên, đừng suy từ đó rằng mọi báo cáo đều phải bỏ parked: một worklist hoặc chỉ tiêu dự kiến có thể cần chúng, nhưng phải mang tên, nguồn và expected riêng.

Bộ kiểm thử cũng nên có ca **khóa có cùng nội dung** và ca **cùng khóa nhưng nội dung khác**. Ca thứ nhất là nhận lại; ca thứ hai cần cơ chế cập nhật/xung đột đã chốt, không được tùy tiện giữ bản đầu hoặc cộng cả hai. Chỉ riêng ví dụ replay trong bảng không chứng minh một luồng delta SAP cụ thể có hỗ trợ mọi kiểu thay đổi.

## 6. Chọn thêm tiền tệ, tỷ lệ và quyền mà không làm bẩn baseline

### 6.1. Tiền tệ: có số tiền mà chưa có kết quả cộng được

Ca mở rộng FX thêm một hóa đơn của C có doanh thu **100 USD**, posted tháng 11, không nằm trong baseline VND. Giả định ca thử đã duyệt tỷ giá cố định `25.000 VND/USD`, mục đích tính toán, không phải báo giá thị trường.

- Kết quả theo nguyên tệ: 215 triệu VND và 100 USD ở hai nhóm tiền tệ.
- Kết quả quy đổi theo giả định: 100 × 25.000 = 2.500.000 VND = 2,5 triệu VND.
- Tổng quy đổi: 215 + 2,5 = 217,5 triệu VND.
- Nếu thiếu tỷ giá bắt buộc: báo phần quy đổi chưa hoàn chỉnh cùng phạm vi ảnh hưởng, không tự trả 215 như thể đã tính đủ.

Ca FX phải ghi loại tỷ giá, ngày lấy tỷ giá, đồng tiền đích, vai trò tiền tệ và cách làm tròn. Không lấy sẵn một amount ở company-code currency rồi quy đổi lần nữa như amount nguyên tệ. Các công cụ SAP có quy tắc aggregation/currency riêng; kiểm kết quả đúng ở lớp thực tế người dùng tiêu thụ, không chỉ ở bảng dữ liệu nguồn.

### 6.2. Tỷ lệ: mẫu số khác nhau mới bắt được phép tính sai

Cho kế hoạch cùng phạm vi tháng 11: A=150, B=50 triệu VND. Một dòng kế hoạch cho mỗi công ty/kỳ/phiên bản, không phải một dòng cho mỗi chứng từ.

| Phạm vi | Actual | Plan | Tỷ lệ thực hiện |
|---|---:|---:|---:|
| A | 135 | 150 | 90% |
| B | 80 | 50 | 160% |
| Tổng | 215 | 200 | 107,5% |

Trung bình `(90% + 160%)/2 = 125%` không phải tỷ lệ tổng của hợp đồng này. Cộng thành 250% cũng sai. Expected tổng là `SUM(actual)/SUM(plan)` trong cùng phạm vi và tiền tệ.

Nếu join kế hoạch A=150 vào năm dòng doanh thu của A rồi cộng plan, plan A bị thành 750; cùng B=50 thành 800. Tỷ lệ sai là `215/800 = 26,875%`. Cần đưa actual và plan về grain tương thích trước khi ghép, hoặc dùng mô hình/aggregation đúng đã kiểm chứng, không chữa bằng `SUM(DISTINCT plan)` vì hai công ty có thể có plan bằng nhau.

Thêm ca plan=0 ở một phạm vi độc lập: actual=20, plan=0. Quy tắc trong bộ này là hiển thị actual 20, plan 0, chênh lệch 20 và tỷ lệ **không áp dụng**; không ép về 0%, không để kết quả vô hạn. Đây là lựa chọn của hợp đồng kiểm thử, không phải tuyên bố mặc định của mọi story SAC.

### 6.3. Quyền là một chiều kiểm chứng, không phải bộ lọc trang trí

Với baseline tháng 11, quy ước phạm vi được phê duyệt của tình huống:

| Tài khoản kiểm thử | Phạm vi | Kỳ vọng doanh thu | Điều không được lộ |
|---|---|---:|---|
| U-A | Chỉ A | 135 | Dòng B, tổng toàn tổ chức 215 nếu không được cấp quyền |
| U-B | Chỉ B | 80 | Dòng A và tổng ngoài phạm vi |
| U-AB | A và B | 215 | Không suy thêm quyền ghi kế hoạch |
| U-0 | Không phạm vi nào | Không có dữ liệu được phép | Cả chi tiết và tổng doanh thu |

Đây là kỳ vọng nghiệp vụ, chưa phải một mô tả cấu hình role đã chạy. Thử qua đúng đường tiêu thụ cuối: preview bằng admin không chứng minh U-A bị giới hạn. Nếu cần một kết quả tổng dành riêng quản lý, hãy định nghĩa quyền và ca thử riêng, không lấy tổng toàn cục xuất sẵn rồi coi việc ẩn dòng chi tiết là đủ.

## 7. Luồng sử dụng bộ mẫu qua các lớp SAP

```mermaid
flowchart TD
    A["Chốt hợp đồng chỉ tiêu và phạm vi"] --> B["Liệt kê lỗi cần phân biệt"]
    B --> C["Dựng chứng từ, dòng và quan hệ tổng hợp"]
    C --> D["Tính độc lập khóa và số kiểm soát"]
    D --> E["Duyệt baseline có phiên bản"]
    E --> F["Chạy nguồn trích xuất hoặc lớp dữ liệu được phép"]
    F --> G["Đối chiếu fact, mô hình và kết quả tiêu thụ"]
    G --> H{"Khóa, số tiền và phạm vi quyền đều khớp?"}
    H -->|"Không"| I["Khoanh vùng bộ lọc, dấu, join và thời điểm"]
    I --> F
    H -->|"Có"| J["Lưu bằng chứng rồi chạy từng ca biến đổi"]
```

Bộ fixture không tự chứng minh kết nối CDS có thể extraction, delta được hỗ trợ hay mô hình nào đã có sẵn trong tenant. Thực hiện theo hai tầng:

1. **Kiểm công thức bằng fixture:** tính trong môi trường kiểm thử/khung tính toán được phép, xác minh logic trên dữ kiện cố định.
2. **Kiểm mapping và tích hợp:** khi có quyền và hệ thống test phù hợp, đối chiếu cùng các vai trò dữ liệu từ đối tượng nguồn đến đích; ghi rõ phần đã đo thật và phần chỉ mô phỏng.

Các điểm đọc bằng chứng:

| Lớp | Kiểm điều gì? | Bằng chứng cần giữ |
|---|---|---|
| API/CDS hoặc tập nguồn được phê duyệt | Đúng grain, khóa, amount/currency, ngày và trạng thái | Tên/phiên bản đối tượng, tham số và mẫu dữ liệu đúng phạm vi |
| Tập fact trong Datasphere/BW | Số khóa, bản ghi hiện hành, quan hệ join, bảng loại trừ | Số dòng trước/sau, phân bố match, chênh lệch theo khóa |
| Mô hình phân tích/query | Dấu, aggregation, tỷ lệ và tiền tệ | Công thức/phiên bản, bộ lọc, actual/plan ở đúng grain |
| SAC hoặc công cụ tiêu thụ | Tổng hợp cuối, scale, filter và quyền người dùng | Kết quả A/B/tổng, vai trò, thời điểm và nhánh không có quyền |

Tài liệu [Define Measures của SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/5a2cf6cf78ee4f03bbd49714d79d8559/903acb8d378d4984af8ad4f694d56529.html) lưu ý một số exception aggregation được thể hiện ở story SAC nhưng không ở data preview. Vì thế, một bài kiểm công thức ở preview không phải bằng chứng đầy đủ cho kết quả cuối. Với BW/ABAP Analytics cũng phải đối chiếu đúng [thứ tự aggregation và công thức](https://help.sap.com/docs/abap-cloud/abap-analytics/4930a72d0f794b0f99d2f66320ad39ae.html) của query thực tế; không áp thứ tự tính của một câu SQL mẫu cho mọi engine.

Khi có chênh lệch, lần theo một khóa cụ thể: nguồn có dòng nào, fact có dòng nào, sau join mỗi khóa lặp mấy lần, measure lấy đúng dấu chưa, story đang dùng bộ lọc/đơn vị nào. Không sửa expected để khớp màn hình trước khi tìm nguyên nhân.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả / nguyên nhân | Cách sửa cụ thể |
|---|---|---|
| Chỉ dùng hóa đơn dương, cùng ngày và cùng công ty | Công thức sai dấu/ngày/khóa vẫn cho kết quả đúng | Thêm D3, D5, D7 và D6; mỗi dòng có mục đích kiểm chứng |
| Lấy kết quả từ công thức sản phẩm làm expected | Hai bên dùng chung lỗi, so sánh luôn PASS | Tính tay theo khóa, nhờ người khác xác nhận và khóa phiên bản expected |
| Kiểm mỗi tổng 215 | A/B có thể sai nhưng bù nhau | So tập khóa, số dòng, A=135/B=80 và tổng 215 đồng thời |
| Thấy journal cân bằng là coi doanh thu đúng | Bản giao trùng cả hai dòng vẫn cân bằng | So khóa duy nhất và giá trị từng dòng; replay D4 không được tăng doanh thu |
| Dùng `ABS` hoặc đảo dấu theo tên chứng từ | Hoàn trả, đảo hoặc nguồn đã signed bị đổi sai | Lập mapping dấu theo trường nguồn và tài khoản; kiểm D1/D3/D5 riêng |
| Xóa gốc vì đã có chứng từ đảo | Mất dấu vết và có thể sai kỳ | Giữ posted movements theo kỳ; kiểm quan hệ riêng khỏi phép cộng fact |
| Gộp parked/Billing chưa FI vào actual | Mất ranh giới “đã ghi sổ”, từ 215 thành 245 hoặc 227 tùy ca | Có bộ lọc/cột trạng thái và danh sách loại trừ; không âm thầm đổi định nghĩa |
| Cộng nhiều tiền tệ hoặc lấy trung bình tỷ lệ | Tổng có đơn vị không hợp lệ hoặc mẫu số sai | Nhóm/quy đổi theo hợp đồng; tổng tỷ lệ từ 215/200 chứ không 125% |
| Sửa file dữ liệu mẫu sau mỗi lần FAIL nhưng không đổi phiên bản | Không biết test đang kiểm quy tắc nào, khó tái hiện | Lưu phiên bản mới và tác động; giữ baseline 1.0 cùng kết quả gốc |
| Dùng chứng từ thật có tên khách hàng/nhân viên để tiện thử | Rò rỉ dữ liệu và có thể mang sai quyền vào test | Dùng dữ liệu tổng hợp hoặc bản đã được phép khử định danh; ghi hạn chế truy cập |

## 9. Bài thực hành

Mỗi bài dưới đây là một ca độc lập. Đơn vị tiền là triệu VND trừ khi ghi rõ khác.

### Bài 1. Dựng một bộ có sức phân biệt

Bạn cần kiểm doanh thu đã posted theo posting date. Bốn đóng góp tháng 11 của A là `+100, −20, +50, −50`; B có `+80`. Mỗi đóng góp có một dòng REV và một dòng AR đối ứng. Thêm một ứng viên parked 30 ngoài tập posted. A và B cố ý dùng trùng một số chứng từ nhưng khác công ty.

Lập bảng cần bàn giao gồm: quy tắc phạm vi/khóa, số dòng posted toàn bộ, số dòng REV tháng 11, expected A/B/tổng, kết quả parked và ba lỗi có thể bị bộ mẫu bắt. Không chỉ ghi một số tổng.

### Bài 2. Chẩn đoán phép ghép

Baseline mục 4 có doanh thu A=135/B=80, tổng 215, sáu dòng REV tháng 11. Sau một join bảng tên, chỉ dòng REV D1 có hai bản khớp VI/EN; năm dòng còn lại mỗi dòng một bản. Không mất dòng nào và các số tiền không đổi.

Tính số dòng và doanh thu sau join sai. Nêu cách sửa điều kiện join, hai kiểm soát cần chạy lại và giải thích vì sao `COUNT(DISTINCT key)=6` vẫn chưa đủ để PASS.

### Bài 3. Kiểm tỷ lệ và tiền tệ

Trong một tập khác, A actual 90/plan 100 triệu VND; B actual 20/plan 50 triệu VND. C có actual 100 USD và plan 200 USD. Tỷ giá giả định của ca là 25.000 VND/USD, không có làm tròn trung gian. Chỉ tiêu tổng là tỷ lệ thực hiện theo tổng đã quy đổi sang VND.

Tính actual/plan tổng VND và tỷ lệ tổng. Nêu kết quả/đánh dấu khi thiếu tỷ giá của C; không được tự loại C rồi báo “đã tính đủ”.

### Bài 4. Nhận lại và xuất bản

Baseline tháng 11 đã được chấp nhận là A=135/B=80/tổng=215. Lượt nhận lại chứa đúng hai dòng D4, cùng khóa và nội dung; sau đó cột công ty dùng để phân nhóm của dòng REV D6 bị map nhầm sang A, trong khi khóa nguồn vẫn giữ B và giá trị 80 không đổi. Hệ thống vẫn báo tổng 215 khi chỉ xem bản sau mapping đã khử nhận lại.

Viết bảng quyết định cho hai kiểm tra độc lập: nhận lại D4 và mapping D6. Mỗi dòng có expected tập khóa/số tiền, kết luận được/không được công bố và bằng chứng cần giữ. Thêm hai ca thử cho U-A và U-0 sau sửa. Đừng coi đây là hai lỗi được phép bù trừ nhau.

## 10. Câu hỏi tự kiểm tra

1. Vì sao một mẫu chỉ có hai công ty với plan bằng nhau có thể không bắt được lỗi trung bình tỷ lệ?
2. Nếu mất cả dòng Nợ và Có của D3, tổng nhật ký vẫn bằng 0. Kiểm soát nào chứng minh dữ liệu doanh thu chưa đủ?
3. Đổi posting date sang document date có thể giữ nguyên tổng hai tháng mà vẫn sai chỉ tiêu ra sao?
4. Vì sao `fixture_id` và nhãn D1 không nên thay cho khóa nguồn khi kiểm nhận lại?
5. Nếu một tổ hợp công ty/kỳ không có dòng trong đích, khi nào được trình bày 0, khi nào phải báo chưa có đủ bằng chứng?

## 11. Đáp án gợi ý

<details>
<summary>Đối chiếu bài thực hành</summary>

**Bài 1.** Bảng bàn giao tối thiểu của ca độc lập này:

| Thành phần | Expected / quy tắc cần bàn giao | Lý do kiểm chứng |
|---|---|---|
| Phạm vi | Ghi rõ hệ nguồn, client, ledger, hai công ty, năm tài chính, posting date tháng 11 và trạng thái `POSTED`; chỉ dòng `REV` góp doanh thu | Tránh trộn parked hoặc một kỳ/ngữ nghĩa ngày khác |
| Khóa | Giữ khóa dòng đầy đủ của đối tượng nguồn, có công ty cùng các thành phần nguồn/năm/chứng từ/dòng đã xác minh | Hai chứng từ trùng số ở A/B vẫn là hai đối tượng hợp lệ |
| Dòng posted | Năm đóng góp tương ứng năm chứng từ hai dòng: **10 dòng FI**, trong đó **5 dòng REV** tháng 11 | Đủ chứng từ và dòng đối ứng, không chỉ khớp tiền |
| Số kiểm soát | A=`100−20+50−50=80`; B=`80`; toàn phạm vi=`160` triệu VND; nhật ký mỗi chứng từ bằng 0 | Kiểm từng công ty và tập khóa trước khi nhận một tổng đúng |
| Ứng viên parked | Một ứng viên 30 ở danh sách riêng; đóng góp vào actual posted là **0** | “Không chọn vào actual” không có nghĩa xóa ứng viên khỏi hồ sơ kiểm thử |
| Ba phản ví dụ | `ABS` cho **300**; bỏ dòng đảo −50 cho **210**; khóa thiếu công ty có thể mất một chứng từ hợp lệ | Mỗi lỗi có số sai hoặc sai tập khóa khác expected để test thực sự phát hiện được |

Đầu ra phải kèm danh sách khóa được chọn và danh sách loại trừ đã xác nhận. Bảng số tiền không thay cho các danh sách đó: hai công ty cùng đạt 80 vẫn có thể bị tráo hoặc thiếu khóa mà tổng 160 chưa phát hiện được.

**Bài 2.** D1 đóng góp 100 bị lặp thêm một lần nên sau join có bảy dòng, A=235/B=80, tổng 315. Chọn đúng phạm vi ngôn ngữ và khóa/hiệu lực để mỗi fact cần một tên chỉ khớp tối đa một dòng; nếu vẫn chồng lấn thì báo ngoại lệ, không chọn tên ngẫu nhiên. Chạy lại phân bố số bản khớp theo từng fact và đối soát A=135/B=80/tổng=215 cùng sáu dòng sau join. Sáu khóa distinct vẫn có thể tồn tại trong bảy bản ghi, vì D1 xuất hiện hai lần.

**Bài 3.** C quy đổi actual=`100×25.000=2.500.000 VND=2,5 triệu`, plan=`200×25.000=5 triệu`. Tổng actual=`90+20+2,5=112,5 triệu`; plan=`100+50+5=155 triệu`; tỷ lệ=`112,5/155≈72,580645%`, nếu hiển thị hai số lẻ là 72,58%. Thiếu tỷ giá thì giữ A/B VND 110/150 và C USD 100/200 trong các nhóm riêng, đánh dấu tổng quy đổi/tỷ lệ toàn phạm vi chưa hoàn chỉnh. Có thể hiển thị tỷ lệ riêng A/B có nhãn phạm vi rõ, không dùng nó thay tổng đầy đủ.

**Bài 4.** Bảng quyết định tối thiểu:

| Kiểm tra | Expected | Quyết định và bằng chứng |
|---|---|---|
| Nhận lại D4 | Vẫn cùng tập khóa hiện hành; toàn kỳ 14 dòng FI, tháng 11 sáu dòng REV, A=135/B=80/tổng=215 | Chỉ đạt khi trước/sau không thêm dòng/tiền; giữ nhận diện lượt nạp, khóa D4 và số kiểm soát; append sai sẽ thành 260 và phải chặn |
| Mapping D6 | D6 vẫn thuộc B, A=135/B=80 dù tổng 215 | Bản mapping A=215/B=0 phải bị chặn; giữ đối chiếu khóa–công ty ở nguồn, mapping và đầu ra, không lấy tổng làm bằng chứng đủ |

Sau sửa, U-A phải thấy 135 trong phạm vi A, không thấy B hoặc tổng ngoài quyền; U-0 không có chi tiết hoặc tổng doanh thu được phép. Đây là ca thử thực tế cần chạy bằng các tài khoản tương ứng, không phải bằng chứng đã chạy chỉ vì ma trận expected đã có.

</details>

<details>
<summary>Đối chiếu câu hỏi tự kiểm tra</summary>

**Câu 1.** Khi mẫu số bằng nhau, trung bình các tỷ lệ có thể trùng tỷ lệ của tổng. Chọn plan khác nhau và actual khác nhau làm hai phương pháp cho kết quả khác, từ đó test mới phân biệt được.

**Câu 2.** Kiểm tập khóa và số dòng kỳ vọng phải thấy thiếu D3/001 và D3/002; doanh thu tháng 11 thành 265 thay 215. Cân bằng chỉ kiểm dòng còn lại, không chứng minh một chứng từ đã nhận đủ.

**Câu 3.** D7 có ngày chứng từ tháng 11 nhưng posting tháng 12. Kéo nó về tháng 11 làm 215 thành 210 và tháng 12 từ −5 thành 0, dù tổng hai tháng vẫn 210. Vì vậy phải kiểm từng kỳ theo vai trò ngày đã cam kết.

**Câu 4.** Nhãn fixture có thể đổi hoặc chỉ duy nhất trong tệp, không thể hiện phạm vi thật. Nhận lại phải so đúng khóa đối tượng nguồn; cùng số chứng từ ở A và B vẫn là hai đối tượng khác nhau.

**Câu 5.** Chỉ trình bày 0 khi phạm vi nguồn, tính đầy đủ của lượt nạp, quy tắc ngày/trạng thái và quyền đều đã xác nhận rằng không có dòng hợp lệ. Nếu đang nạp thiếu, lỗi quyền hoặc bộ lọc chưa rõ, “không có dòng” là chưa biết, không phải 0 có bằng chứng.

</details>

## 12. Checklist nghiệm thu bộ mẫu

- [ ] Mã và phiên bản hợp đồng chỉ tiêu đã được xác nhận trước khi chạy công thức.
- [ ] Mỗi ca có mục đích bắt một lỗi cụ thể, không chỉ tăng số lượng dữ liệu.
- [ ] Nguồn/client/ledger/công ty/năm và grain dòng được ghi rõ, không mất định dạng khóa.
- [ ] Tập posted, parked và Billing chưa FI được tách đúng ý nghĩa.
- [ ] Có gốc, đảo, điều chỉnh và trường hợp ngày ở biên kỳ với expected độc lập.
- [ ] Dấu nguồn, dấu chuẩn hóa và dấu hiển thị không bị áp lặp.
- [ ] Expected có tập khóa, số dòng, số tiền theo công ty/kỳ và tổng, do người độc lập kiểm tra.
- [ ] Các ca tiền tệ, làm tròn, plan 0 và tỷ lệ tổng có quy tắc chấp nhận cụ thể.
- [ ] Đã thử nhận lại và kiểm cả số bản ghi hiện hành, không chỉ tổng cân bằng nhật ký.
- [ ] Sau join có phân bố số bản khớp theo fact và không mất/nhân dòng ngoài thiết kế.
- [ ] Kết quả cuối được kiểm theo vai trò người dùng, kể cả tài khoản không có quyền.
- [ ] Bằng chứng phân biệt rõ kết quả giả lập, test đã chạy và điều kiện chưa được xác minh trên tenant.

## 13. Ghi nhớ

Bộ mẫu tốt là một lập luận có thể chạy lại: **quy tắc → chứng từ → khóa được chọn → phép tính độc lập → số kiểm soát → phản ví dụ**. Một vài dòng được chọn đúng có giá trị hơn hàng nghìn dòng mà mọi cách tính đều vô tình cho ra cùng một tổng. Đừng để expected, dữ liệu và công thức thay đổi cùng nhau mà không có phiên bản và người xác nhận.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức dùng để kiểm tra định danh dữ liệu và hành vi công cụ đã nhắc đến. Chọn đúng edition, release, đối tượng và kiểu mô hình của hệ thống thực tế; bộ fixture trong bài không phải nội dung SAP chuẩn được cung cấp sẵn.

1. [SAP S/4HANA Cloud — Operational Journal Entry Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/efabeff3bf8b4066ac03f0965d0a9327.html): tra trường định danh posting view item, debit/credit và các thông tin reversal/clearing; không đồng nhất grain này với mọi ledger item.
2. [SAP S/4HANA — Journal Entry Item Browser (C_JournalEntryItemBrowser)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/98a0b7ae68b14856acad8228201f77d7.html): tra đúng CDS view được tài liệu này định danh, gồm chiều ledger, công ty, ngày, tiền tệ và reference của journal item; không coi mọi view có tên gần giống là cùng một nguồn.
3. [SAP S/4HANA — Park Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/3c6ed253913e4608e10000000a174cb4.html): đối chiếu ý nghĩa parking so với việc cập nhật transaction figures, tránh coi chứng từ chờ là actual đã posted.
4. [SAP ABAP Analytics — Aggregation Steps](https://help.sap.com/docs/abap-cloud/abap-analytics/4930a72d0f794b0f99d2f66320ad39ae.html): tra thứ tự aggregation, công thức và xử lý currency/unit khi thiết kế kết quả kỳ vọng ở lớp query.
5. [SAP Datasphere — Define Measures](https://help.sap.com/docs/SAP_DATASPHERE/5a2cf6cf78ee4f03bbd49714d79d8559/903acb8d378d4984af8ad4f694d56529.html): tra aggregation, exception aggregation, currency/unit và khác biệt giữa preview với kết quả story.
6. [SAP Analytics Cloud — Work with Currencies in a Standard Model](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/92cab98504dc479fb19740a2715241bd.html): tra mô hình tiền tệ và chuyển đổi để chọn ca kiểm đúng đơn vị, không cộng lẫn nguyên tệ.
