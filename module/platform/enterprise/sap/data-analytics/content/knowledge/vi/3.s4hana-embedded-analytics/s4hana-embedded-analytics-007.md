# Kiểm tra số liệu khi chuyển ứng dụng qua điều hướng ngữ nghĩa

> Điều hướng thành công chỉ chứng minh rằng một ứng dụng đích đã được mở, chưa chứng minh nó đang trả lời cùng câu hỏi với ô số ở ứng dụng nguồn. Muốn chấp nhận đường đi này, phải truy được ngữ cảnh được gửi, ngữ cảnh đích thực sự áp dụng, tập chứng từ và quyền của người dùng ở cả hai phía.

## Mục tiêu học tập

- Phân biệt intent, target mapping và ngữ cảnh dữ liệu với định nghĩa chỉ tiêu của ứng dụng đích.
- Lập hợp đồng chuyển công ty, khách hàng, kỳ, ledger, tiền tệ và điều kiện chọn từ ô tổng hợp đến danh sách chứng từ.
- Đối chiếu tập khóa, số dòng và số tiền sau điều hướng, kể cả khi hai màn hình dùng quy ước dấu khác nhau.
- Khoanh vùng sai lệch do mất bộ lọc, đổi loại ngày, khác nguồn hoặc thay đổi thời điểm dữ liệu.
- Thiết kế ca thử quyền, default cá nhân và điều hướng ngược mà không biến tham số giao diện thành cơ chế cấp quyền.

## 1. Một đường dẫn không phải một hợp đồng số liệu

Trong SAP Fiori launchpad, **intent** kết hợp một đối tượng ngữ nghĩa và một hành động. Target mapping phân giải intent thành đích thực tế. Thông tin này giúp tách ý định nghiệp vụ khỏi địa chỉ triển khai, nhưng không bảo đảm hai ứng dụng dùng cùng nguồn hay cùng công thức đo.

Ví dụ minh họa, không phải tên semantic object/action chuẩn được bảo đảm tồn tại trên tenant:

```text
Nguồn: chọn ô doanh thu của một khách hàng
Ý định: xem các dòng kế toán giải thích ô được chọn
Đích thực tế: ứng dụng danh sách dòng kế toán được cấu hình cho người dùng
Ngữ cảnh: công ty + khách hàng + kỳ + ledger + tiền tệ + loại tài khoản
```

Cùng một intent có thể được phân giải theo nội dung và vai trò được cấp. Vì vậy hồ sơ kiểm thử phải ghi lại ứng dụng đích thực tế, không chỉ nhãn liên kết. Các khả năng truyền và tiếp nhận cũng phụ thuộc ứng dụng, phiên bản SAPUI5/Fiori elements và edition/release S/4HANA đã triển khai.

Có ba mức thành công độc lập:

| Mức | Bằng chứng cần có | Chưa chứng minh được |
|---|---|---|
| Mở được ứng dụng | Đích đúng danh tính, tải thành công, có quyền chạy | Đã nhận đủ các giới hạn chọn |
| Nhận đúng ngữ cảnh | Các điều kiện hữu hiệu của đích khớp hợp đồng | Nguồn, grain và measure đã tương đương |
| Giải thích đúng ô số | Dòng chứng từ, phép tính, mốc dữ liệu và quyền khớp | Các đường điều hướng khác hoặc vai trò khác cũng đạt |

Không sửa tay số ở ứng dụng đích cho bằng nguồn. Mục tiêu là chứng minh vì sao đúng hoặc chỉ ra khác biệt nghiệp vụ hợp lệ, không phải làm hai ảnh màn hình giống nhau.

### 1.1. Ba loại chuyển ứng dụng thường gặp

1. **Từ ô tổng hợp sang danh sách dòng:** cần bảo toàn phạm vi của ô, rồi giải thích số tổng bằng tập chi tiết.
2. **Từ dòng sang chứng từ:** cần đủ khóa đối tượng trong đúng hệ thống/client, công ty, năm và cấp dòng nếu liên quan. Số chứng từ hiển thị riêng lẻ thường không đủ.
3. **Từ một báo cáo sang báo cáo khác:** cần xác minh quan hệ giữa hai chỉ tiêu. Phát sinh doanh thu, số dư công nợ và tổng giá trị hóa đơn không tự tương đương chỉ vì đều có trường khách hàng.

Bài học tập trung kiểm chứng dữ liệu và bằng chứng bàn giao. Cấu hình target mapping hoặc viết extension chỉ được thực hiện trong một nhiệm vụ triển khai riêng có phạm vi và quyền thay đổi phù hợp.

## 2. Tách điều được gửi khỏi điều đích đã dùng

### 2.1. Các lớp ngữ cảnh

Nguồn có thể chứa bộ lọc toàn trang, bộ lọc query, biến bắt buộc, lựa chọn ô, hierarchy, version hoặc trạng thái trình bày. Không được giả định tất cả đều tự động sang đích.

Selection variant là một hợp đồng truyền lựa chọn phức hợp trong những luồng SAP Fiori hỗ trợ nó. Nó có thể biểu diễn tham số và giới hạn chọn, không chỉ một giá trị đơn. Theo hợp đồng Selection Variants của launchpad được dẫn ở cuối bài, khi dùng cơ chế này phải đưa toàn bộ giới hạn chọn vào selection variant, kể cả giới hạn đã có dưới dạng tham số tường minh. Nếu đồng thời truyền thêm một tham số giá trị đơn thì nó phải khớp giới hạn giá trị đơn tương ứng, không gửi hai giá trị mâu thuẫn.

Ứng dụng nhận phải hiểu tên ngữ nghĩa và chuyển sang trường cục bộ đúng nghĩa. `Ngày tháng 11` không đủ rõ để quyết định đó là Posting Date, Document Date hay ngày chốt số dư. Hai trường cùng mang kiểu Date nhưng có thể phục vụ hai phép chọn khác nhau.

| Lớp | Cần lưu | Lỗi dễ bị bỏ qua |
|---|---|---|
| Ngữ cảnh nguồn hữu hiệu | Filter/biến, lựa chọn ô, quyền, mốc dữ liệu | Chỉ chụp thanh filter, bỏ điều kiện query |
| Phần nguồn gửi | Trường, giá trị, khoảng, loại trừ và đơn vị | Mất đầu/cuối khoảng hoặc danh sách nhiều giá trị |
| Quy tắc chuyển | Trường nguồn → nghĩa nghiệp vụ → trường đích | Ghép FiscalYear với kỳ theo lịch không đúng |
| Phần đích chấp nhận | Tham số/bộ lọc hữu hiệu sau xử lý inbound | Có giá trị trong payload nhưng đích không dùng |
| Kết quả đích | Query đã chạy, dòng/khóa, tổng và trạng thái tải | Giao diện còn kết quả của lần chạy trước |

Tên kỹ thuật chỉ nên ghi sau khi xác minh trên đúng cặp ứng dụng. Không gán tên trường từ một ví dụ SAPUI5 cho mọi app S/4HANA.

### 2.2. Default và biến thể không thay thế việc kiểm tra inbound

Tài liệu inbound của SAP Fiori elements mô tả việc xử lý ngữ cảnh vào và điền filter bar cho những mẫu hỗ trợ, với quy tắc riêng cho các cách khởi chạy và loại ứng dụng. Đây không phải lời hứa rằng mọi app, mọi trường đều nhận tất cả context.

Cần kiểm tra ít nhất ba đường vào: mở từ tile, mở từ ô nguồn và mở lại một biến thể đã lưu. Một default cá nhân hay biến thể cũ có thể làm người kiểm thử tưởng đang xem cùng phạm vi trong khi điều kiện hữu hiệu khác nhau. Ghi cả trạng thái thực tế sau inbound, không chỉ tên biến thể.

Với target mapping, tham số bắt buộc, tùy chọn, giá trị mặc định và cách xử lý tham số bổ sung có ý nghĩa khác nhau. Việc điền tham số URL không chứng minh ứng dụng thực sự sử dụng nó làm bộ lọc dữ liệu.

### 2.3. Ngữ cảnh riêng của ứng dụng phân tích

Review booklet là một ví dụ cần đọc hướng dẫn riêng: SAP mô tả chuyển bộ lọc/ngữ cảnh từ booklet sang app, đồng thời lưu ý nội dung có thể lệch nếu context không được chuyển chính xác. Một trang booklet cụ thể còn có định danh trang riêng khi được dùng làm đích.

Không suy hành vi này sang mọi analytical list page, dashboard hay app cũ. Khi một hierarchy node đại diện nhiều công ty hoặc đơn vị, đích phải nhận được phạm vi tương đương hoặc giải thích giới hạn của đường điều hướng. Nhãn node trên màn hình không đủ thay thế danh sách thành viên và phiên bản hierarchy.

## 3. Hồ sơ chuyển ngữ cảnh cần bàn giao

Hồ sơ đủ tốt cho phép người khác tái hiện cùng phép thử mà không phải hỏi lại “lúc bấm đang lọc gì?”. Nó bao gồm danh tính hai app, điều kiện chọn, đối tượng đo và kết quả kỳ vọng.

| Nhóm | Nội dung tối thiểu | Cách kiểm chứng |
|---|---|---|
| Đích triển khai | Edition/release, system/client, app nguồn/đích, query/provider được dùng | Thông tin kỹ thuật và tài liệu đúng phiên bản |
| Đường đi | Điểm bấm, semantic object/action, target mapping đã phân giải | Bằng chứng cấu hình/điều hướng được người có quyền cung cấp |
| Phạm vi tổ chức | Công ty, khách hàng, tổ chức khác và tổ hợp quyền | So context nguồn với filter hữu hiệu và kết quả đích |
| Thời gian | Vai trò ngày, lịch tài chính, năm/kỳ, khoảng và mốc chốt | Chứng từ sát biên và dữ kiện thay đổi muộn |
| Đo lường | Ledger, tài khoản, trạng thái posted, measure, dấu, tiền tệ/đơn vị | Tính lại từ nguồn được phép |
| Grain và khóa | Ô nguồn tổng hợp theo gì; một dòng đích là gì; khóa đầy đủ | So số dòng, số khóa phân biệt và tập khóa |
| Quyền | Người chạy, quyền app, quyền dữ liệu và quyền mở chứng từ | Tài khoản đại diện, ca được phép và bị từ chối |
| Bằng chứng | Run ID, thời điểm, tiêu chí đạt, phần thiếu và người xác nhận | Giữ bản kết quả và log không chứa dữ liệu ngoài scope |

Nếu chưa có bằng chứng kỹ thuật cho một trường, ghi “chưa xác minh”, không tự coi là đã truyền. Không lưu token, session cookie, thông tin đăng nhập hay toàn bộ URL mang dữ liệu nhạy cảm vào tài liệu học tập hoặc ticket rộng người xem.

### 3.1. Chốt phép so trước khi chạy

- Nếu nguồn đo doanh thu còn đích hiển thị các dòng REV với dấu FI, phải có quy tắc đổi dấu được xác nhận, không dùng trị tuyệt đối tùy tiện.
- Nếu đích mở toàn bộ bút toán cân bằng, tổng tất cả tài khoản có thể bằng 0. Không so 0 này với doanh thu.
- Nếu nguồn là số dư tại ngày chốt còn đích là phát sinh trong khoảng ngày, phải chọn đúng đường drill-down hoặc định nghĩa phép cầu nối, không ép hai tổng bằng nhau.
- Nếu đích có grain khác, cần quan hệ/nhóm để đối chiếu; không dùng số dòng khác nhau làm kết luận lỗi ngay.

Điều kiện bất biến có thể là cùng tập khóa và cùng tổng sau chuẩn hóa; hoặc một công thức cầu nối được duyệt. Phải chọn trước một trong hai, tránh đổi tiêu chí sau khi thấy số.

## 4. Luồng kiểm chứng xuyên hai ứng dụng

```mermaid
flowchart TD
    A["Chọn ô và chốt câu hỏi nghiệp vụ"] --> B["Ghi filter, quyền và mốc dữ liệu nguồn"]
    B --> C["Lập tập khóa và số tiền kỳ vọng"]
    C --> D["Thực hiện đúng điểm điều hướng"]
    D --> E["Xác nhận app đích thực tế"]
    E --> F["Đọc tham số và filter hữu hiệu"]
    F --> G{"Ngữ cảnh tương đương?"}
    G -->|"Không"| H["Khoanh vùng trường mất hoặc đổi nghĩa"]
    G -->|"Có"| I["Chạy truy vấn đích và so tập khóa"]
    I --> J["Đối chiếu measure, dấu và tiền tệ"]
    J --> K["Thử quyền âm tính và dữ liệu đến muộn"]
    H --> L["Ghi kết quả, giới hạn và người xác nhận"]
    K --> L
```

Các bước thực hiện trong môi trường kiểm thử được phép:

1. Cố định bản dữ liệu kiểm soát hoặc ghi mốc nguồn có thể tái hiện. Không thử đồng thời với nhiều thay đổi không được ghi nhận.
2. Ghi giá trị ô nguồn, tọa độ ô theo các chiều và filter/biến hữu hiệu. Nếu chọn ô tổng công ty khác với ô khách hàng, lập hai ca riêng.
3. Chọn liên kết đúng như người dùng nghiệp vụ. Ghi app đích thực tế và khả năng target thay đổi theo vai trò.
4. Trước khi kết luận, xác nhận đích đã nạp xong kết quả của context mới, không còn dữ liệu cũ hoặc thông báo chưa thực thi.
5. So context theo hợp đồng. Khoanh vùng mất giới hạn, đổi tên sai, sai khoảng hoặc default không mong đợi.
6. So tập khóa và số dòng ở grain đã chốt; sau đó so tổng theo công ty, khách hàng và loại tiền, không chỉ một grand total.
7. Thử ca người dùng không có quyền chi tiết. Hoàn tất bằng kết quả đạt/chưa đạt, bằng chứng và hạn chế của đường đi.

Nếu không được quyền xem payload hay cấu hình kỹ thuật, người kiểm thử nghiệp vụ vẫn có thể ghi filter hữu hiệu và kết quả chứng từ; phần bằng chứng còn thiếu phải được giao đúng người, không vượt quyền để thu thập.

## 5. Sản phẩm mẫu: ô doanh thu 80 và danh sách bốn dòng

### 5.1. Phạm vi và dữ liệu giả định

Case sau hoàn toàn giả định, không phải kết quả chạy trên một tenant thật. Nguồn S và đích T là nhãn học tập, không phải App ID hoặc semantic object của SAP. Người triển khai phải thay bằng định danh đã tra cứu đúng hệ thống.

Hợp đồng: doanh thu của công ty 1000, khách hàng C01, ledger 0L, các dòng doanh thu đã posted theo Posting Date từ 1/11/2026 đến 30/11/2026, tiền tệ VND. Đơn vị trong bảng là **triệu VND**. Đã xác nhận REV là tập tài khoản kiểm soát của bài; đây không phải một tài khoản chuẩn chung cho mọi doanh nghiệp.

Case dùng năm tài chính trùng năm dương; thuộc tính khách hàng trên dòng REV đã được ánh xạ và xác nhận trong bộ kiểm soát, không giả định mọi dòng FI đều tự mang đủ chiều khách hàng.

Dấu FI chuẩn hóa trong bài: ghi nợ dương, ghi có âm. Đóng góp doanh thu bằng số đối của dòng REV. Không áp quy tắc này cho mọi tài khoản hoặc cho số nguồn đã được đổi dấu sẵn.

| Mã dòng kiểm soát | Công ty | Khách hàng | Posting Date | Ledger | FI signed của REV | Đóng góp doanh thu |
|---|---|---|---|---|---:|---:|
| K1 | 1000 | C01 | 05/11/2026 | 0L | −100 | +100 |
| K2 | 1000 | C01 | 10/11/2026 | 0L | +20 | −20 |
| K3 | 1000 | C01 | 29/11/2026 | 0L | −50 | +50 |
| K4 | 1000 | C01 | 30/11/2026 | 0L | +50 | −50 |
| K5 | 1000 | C02 | 15/11/2026 | 0L | −40 | +40 |
| K6 | 2000 | C01 | 18/11/2026 | 0L | −60 | +60 |

K1 là hóa đơn, K2 là credit memo đã posted độc lập; K3 và K4 là một cặp phát sinh/đảo giữ nguyên dấu vết. Các ký hiệu K1–K6 chỉ là nhãn. Khóa đối soát thực phải bao gồm ngữ cảnh hệ thống/client, company code, fiscal year, accounting document, dòng và ledger nếu grain nguồn yêu cầu. Không điều hướng tới object chỉ bằng “K1”.

Dữ liệu kiểm tra loại trừ, độc lập với bảng sáu dòng:

| Nhãn | Khác baseline ở đâu? | Đóng góp nếu bị lấy nhầm |
|---|---|---:|
| X-DATE | 1000/C01, Posting Date 01/12/2026, Document Date 30/11/2026, 0L/VND | +30 triệu VND |
| X-LEDGER | 1000/C01, tháng 11, ledger 2L thay vì 0L, VND | +15 triệu VND |
| X-CC | Dòng K6 của công ty 2000 | +60 triệu VND |
| X-CURR | 1000/C01, tháng 11/0L nhưng số tiền 10 USD | Không có tổng chung hợp lệ với VND |

Không cộng các ca sai độc lập với nhau. Một phép thử đổi loại ngày chỉ thêm X-DATE; một phép thử bỏ ledger chỉ thêm X-LEDGER. X-CURR phải tạo nhóm riêng hoặc được quy đổi theo hợp đồng tỷ giá xác định, không cộng thành 90 một cách vô nghĩa.

### 5.2. Tính số nguồn và kỳ vọng đích

Nguồn S có các ô:

- Công ty 1000/C01: `100 − 20 + 50 − 50 = 80`.
- Công ty 1000/C02: `40`; tổng công ty 1000 là `120`.
- Công ty 2000/C01: `60`; toàn phạm vi hai công ty là `180`.

Người dùng chọn **ô 1000/C01=80**, không chọn grand total 180. T phải trả đúng bốn khóa K1–K4 ở grain dòng REV; FI signed của chúng là `−100 +20 −50 +50 = −80`. Sau quy tắc `doanh thu = −FI signed`, số đối chiếu là 80.

Nếu T mở trang chứng từ K1 có cả AR +100 và REV −100 thì tổng bút toán bằng 0 là hợp lệ cho bút toán cân bằng. Phép đối chiếu với ô doanh thu phải xét dòng REV −100 hoặc dùng cầu nối đúng đối tượng, không kết luận K1 không có doanh thu vì tổng toàn bút toán bằng 0.

### 5.3. Hồ sơ điều hướng đã chốt

```yaml
navigation_test: NAV-007-01
source:
  app_label: S_TEST_REVENUE
  selected_cell: company1000_customerC01
  measure: revenue_normalized
  expected_value_million_vnd: 80
  source_cutoff: R1_frozen_test_dataset
intended_target:
  app_label: T_TEST_POSTED_REVENUE_LINES
  grain: one_posted_revenue_line
context_contract:
  company_code: "1000"
  customer: "C01"
  fiscal_year: "2026"
  ledger: "0L"
  date_role: PostingDate
  date_interval_inclusive: ["2026-11-01", "2026-11-30"]
  currency: VND
  account_scope: approved_REV_set
  status_scope: posted
expected:
  distinct_keys: [K1, K2, K3, K4]
  rows: 4
  fi_signed_million_vnd: -80
  revenue_million_vnd: 80
not_yet_evidence:
  semantic_object_action: resolve_from_actual_app_pair
  target_app_identity: verify_in_test_system
  local_parameter_names: confirm_with_app_owner
```

Đây là **hồ sơ học tập**, không phải payload SelectionVariant hay cấu hình chạy được của SAP. Các trường “not_yet_evidence” ngăn người đọc hiểu nhãn giả định là cấu hình đã nghiệm thu. Với dự án thật, điền giá trị thực và đính kèm bằng chứng; không giữ nhãn giả rồi ghi PASS.

| Điều kiện nguồn | Đích phải thực sự áp dụng | Bằng chứng bắt buộc |
|---|---|---|
| Ô 1000/C01 | Đồng thời công ty 1000 và khách hàng C01 | Filter hữu hiệu và tập K1–K4 |
| Kỳ tháng 11 theo Posting Date | Cùng vai trò ngày và khoảng bao gồm hai biên | K4 được lấy; X-DATE không được lấy |
| Ledger 0L, posted, REV | Cùng ledger/trạng thái/tập tài khoản | X-LEDGER bị loại; so dòng kế toán đúng loại |
| VND và đơn vị triệu | Cùng loại tiền và phép scale được giải thích | Không trộn USD, không so 80 với 80.000.000 mà bỏ đơn vị |
| Bản R1 | Cùng snapshot/mốc kiểm soát hoặc cầu nối thay đổi | Biên bản nạp/truy vấn và ca thay đổi có giải thích |

### 5.4. Các kết quả sai và đúng cần phân biệt

| Quan sát độc lập ở đích | Chẩn đoán từ fixture | Kết luận |
|---|---|---|
| K1–K4, FI −80, revenue 80 | Đúng tập khóa, đúng phép đổi dấu | Đạt phần số liệu nếu các điều kiện khác đã có bằng chứng |
| Chỉ K1/K2, revenue 80 | Thiếu cặp +50/−50 nhưng net tình cờ đúng | Không đạt: mất trace và không đầy đủ |
| K1–K5, revenue 120 | Mất lựa chọn khách hàng C01 | Không đạt dù đích mở đúng app |
| K1–K4 và K6, revenue 140 | Mất công ty; cùng khách hàng xuất hiện ở 2000 | Không đạt, có thể đồng thời là lỗi quyền |
| K1–K4 và X-DATE, revenue 110 | Đích dùng Document Date hoặc khoảng sai | Không đạt hợp đồng Posting Date |
| K1–K4 và X-LEDGER, revenue 95 | Không giữ ledger 0L | Không đạt |
| Bốn khóa đúng nhưng raw FI −80 | Dấu nguồn và measure khác lớp | Chấp nhận −80 ở cột FI nếu cầu nối và nhãn rõ ràng |
| Chưa có kết quả mới, còn bảng cũ 80 | Không có bằng chứng đã chạy context mới | Chưa đủ căn cứ, không ghi PASS chỉ vì thấy 80 |

### 5.5. Ba quyết định thiết kế

1. **So tập khóa trước số tổng:** K3/K4 triệt tiêu làm net không đổi. Dùng cả số khóa và tập khóa mới phát hiện điều hướng bỏ cặp đảo.
2. **Đưa ngữ nghĩa ngày, ledger và dấu vào hợp đồng:** lỗi 110, 95 và −80 không cùng nguyên nhân. Tách lớp giúp không sửa mapping tiền khi thực tế sai filter.
3. **Bằng chứng theo người dùng, không chỉ theo đường dẫn:** cùng link có thể phân giải hoặc trả dữ liệu khác theo vai trò. Kết quả của admin không đại diện người dùng nghiệp vụ.

### 5.6. Ngoại lệ: nguồn và đích lệch thời điểm

Sau bản R1, một credit memo hợp lệ K7 làm giảm doanh thu 1000/C01 thêm 10 trong tháng 11. Nếu S vẫn giữ kết quả R1=80 nhưng T truy vấn sau thay đổi và có K1–K4/K7 thì T đúng theo dữ liệu mới là 70.

Không gọi đây là “mất tham số” chỉ dựa vào chênh lệch −10. Phải chứng minh K7 đã posted trong scope, xác định thời điểm dữ liệu S/T và làm mới cả hai theo cùng mốc được phép. Giữ bằng chứng R1; một lần truy vấn mới không tự viết lại bản công bố cũ.

Nếu không thể tái hiện mốc cũ, đánh dấu phần so R1 chưa thể xác nhận và lập cầu nối K7=−10. Không sửa bộ lọc để giấu K7 cho bằng 80.

## 6. Khoanh vùng lỗi mà không đổi bừa dữ liệu

Tách một sai lệch thành năm câu hỏi:

1. **Đúng app không?** Tên hiển thị có thể giống; ghi app/query/provider và bản target mapping thực tế theo vai trò.
2. **Đúng ngữ cảnh không?** So từng trường từ nguồn, qua phần gửi, sang filter hữu hiệu; chú ý interval, exclude, nhiều giá trị và trường không được hỗ trợ.
3. **Đúng đối tượng đo không?** Phát sinh, số dư, FI raw, số hiển thị, thuế và tiền đã quy đổi là các phép đo khác nhau.
4. **Đúng thời điểm không?** Hoàn tất truy vấn, thay đổi nguồn sau cutoff, cache hoặc bản kết quả cũ cần được nhận diện bằng bằng chứng chứ không suy đoán.
5. **Đúng quyền không?** Giới hạn dữ liệu có thể làm hai người thấy số khác đúng thiết kế. Một quyền bị thiếu cũng có thể làm đích từ chối dù link tồn tại.

Cách kiểm tra có kiểm soát: thay một yếu tố mỗi lần, giữ lại trạng thái trước và kết quả mong đợi. Ví dụ thử riêng Document Date với X-DATE rồi trả về Posting Date; không đồng thời bỏ ledger, đổi tiền tệ và chạy dưới admin.

Mở trực tiếp T với cùng filter là một phép chẩn đoán hữu ích: nếu trực tiếp đúng còn inbound sai, tập trung hợp đồng điều hướng. Nếu cả hai sai, kiểm tra định nghĩa hoặc triển khai đích. Phép này chưa tự chứng minh mapping là lỗi duy nhất; còn phải so cùng người dùng, phiên bản và thời điểm.

## 7. Quyền và điều hướng ngược là các cổng nghiệm thu riêng

### 7.1. Quyền tổng hợp không kéo theo quyền chứng từ

| Vai trò giả định | Nguồn được phép | Khi chọn ô 1000/C01 | Kỳ vọng đích |
|---|---|---|---|
| U-A | Dữ liệu công ty 1000; C01=80, công ty=120 | Được xem bốn dòng cùng phạm vi | K1–K4, không K6 |
| U-AB | Cả 1000/2000; tổng 180 | Vẫn chọn riêng ô 1000/C01 | K1–K4, không tự mở rộng thành 140 |
| U-AGG | Được xem aggregate 1000/C01=80, không được xem chi tiết | Link có thể ẩn hoặc bị từ chối theo thiết kế | Không trả khóa/dòng chứng từ; không cấp thêm quyền bằng cách truyền filter |
| U-0 | Không được xem tập dữ liệu | Không được suy ra tổng hoặc danh sách qua direct link | Từ chối/không có dữ liệu theo thiết kế đã duyệt, không lộ 80 hay K1–K4 |

Bảng là yêu cầu cho case, không phải role chuẩn SAP. Mô hình phân quyền phải được xác minh theo edition và hệ triển khai. SAP S/4HANA Cloud Public Edition có hướng dẫn riêng về IAM app/business role; không áp máy móc sơ đồ đó sang mọi deployment.

Thử cả đi theo link và mở đích trực tiếp với tham số bị thay đổi trong môi trường kiểm thử được phép. Đích/backend phải thực thi quyền, không chỉ dựa vào ẩn nút hoặc bộ lọc URL. Không đề nghị cấp quyền rộng cho U-A để “chứng minh số đúng”.

### 7.2. Trở về nguồn không có nghĩa dữ liệu vẫn nguyên mốc

Sau khi quay lại S, ghi liệu filter và ô đã chọn được khôi phục, có phải chạy lại query hay còn ảnh cũ. Một trạng thái giao diện được giữ không phải snapshot dữ liệu được khóa. Nếu đã xuất hiện K7 thì cần phân biệt source đang hiển thị R1 hay lần chạy mới 70.

Kiểm thử lặp lại với default của người dùng khác, biến thể lưu trước đó và một đường vào trực tiếp. Với selection nhiều công ty, hierarchy hoặc loại trừ, phải có ca riêng; không ngoại suy từ thành công của một single-value.

Ví dụ ca độc lập trên cùng bộ kiểm soát R1: người dùng được phép cả hai công ty chọn công ty `{1000, 2000}`, Posting Date từ 1 đến 30/11, ledger 0L và **loại trừ C02**. Nếu đúng cặp app hỗ trợ dạng chọn này, đích phải giữ K1–K4/K6, năm khóa và doanh thu `80 + 60 = 140`; mất điều kiện loại trừ sẽ lấy thêm K5 và thành 180. Phải kiểm cả tập khóa lẫn bộ lọc hữu hiệu. Nếu đích không hỗ trợ dạng chọn, ghi giới hạn và chọn đường phân tích khác được duyệt, không thu hẹp ngầm về một công ty cho ca thử qua.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đích mở được nên ghi điều hướng PASS | Có thể trả sai scope hoặc dữ liệu cũ | Tách cổng mở app, nhận context và đối chiếu số |
| So tên trường thay vì nghĩa | Posting Date bị thay bằng Document Date, ra 110 | Lập map nghĩa–trường và chứng từ sát biên |
| Chỉ so net 80 | Thiếu K3/K4 vẫn lọt | So bốn khóa, số dòng và tiền từng dòng |
| So 80 với raw −80 rồi đổi dấu tùy tiện | Có thể đảo dấu lần hai hoặc che credit memo | Giữ hợp đồng nguồn→measure và đối chiếu +100/−20 |
| Dùng URL/filter như phân quyền | U-A có thể lộ công ty 2000 hoặc U-0 thấy tổng | Kiểm quyền tại đích/backend và ca direct-link âm tính |
| Thử bằng admin rồi nghiệm thu cho mọi role | Không bắt target theo role hoặc thiếu quyền thật | Chạy tài khoản đại diện với kỳ vọng riêng |
| Quên ledger, tiền tệ hoặc loại tài khoản | Số 95, tiền hỗn hợp hoặc tổng bút toán 0 bị so sai | Cố định measure, đơn vị, ledger và account scope |
| Lưu tên biến thể mà không lưu giá trị hữu hiệu | Không tái hiện được context nguồn/đích | Ghi giá trị thực, nguồn default và cách khởi chạy |
| Bắt hai lần chạy lệch thời điểm phải bằng nhau | Loại K7 để số giả bằng 80 | Chốt mốc hoặc lập cầu nối thay đổi −10 |
| Coi mọi app hỗ trợ cùng selection variant | Range/exclusion/hierarchy có thể mất | Kiểm tài liệu đúng phiên bản và ca từng dạng chọn |

## 9. Bài thực hành

### Bài 1. Lập hợp đồng trước khi điều hướng

App S hiển thị doanh thu đã posted của 1000/C01 trong tháng 11/2026 là 80 triệu VND, ledger 0L, theo Posting Date. App T là danh sách dòng REV với FI signed; expected gồm K1=−100,K2=+20,K3=−50,K4=+50. Một default cá nhân tại T đang là công ty 2000; chưa biết inbound có tiếp nhận trường khách hàng hay không.

Lập bảng ít nhất tám mục cần kiểm tra, gồm nguồn, ngữ cảnh đích phải dùng, bằng chứng và kỳ vọng. Chỉ rõ kết luận nào chưa được phép ghi nếu chưa xác minh inbound.

### Bài 2. Tổng bằng nhau nhưng không đúng

Nguồn chọn 1000/C01, expected doanh thu 80 từ bốn khóa K1:+100,K2:−20,K3:+50,K4:−50. Kết quả T chỉ có K1,K2, tổng 80, hai khóa phân biệt; field công ty/khách hàng/kỳ/ledger hiển thị đúng. Không có thay đổi nguồn sau cutoff.

Đưa ra kết luận, hai phép kiểm tiếp theo và tiêu chí để ca thử được chấp nhận. Không được thêm dòng trống hoặc tổng điều chỉnh để bù.

### Bài 3. Phân biệt lỗi context và đổi dấu

Baseline gồm bốn khóa K1–K4 như Bài 2; raw FI tương ứng −100,+20,−50,+50. X-DATE có Posting Date 1/12, Document Date 30/11, revenue +30. X-LEDGER là tháng 11 ledger 2L, revenue +15. Ba kết quả độc lập:

- R-A trả K1–K4 và X-DATE, revenue 110.
- R-B trả K1–K4, cột FI signed −80; chưa có cột revenue.
- R-C trả K1–K4 và X-LEDGER, revenue 95.

Lập bảng giả thuyết, bằng chứng cần kiểm và kết quả kỳ vọng sau xử lý. Không coi việc lấy trị tuyệt đối của mọi dòng là phương án hợp lệ.

### Bài 4. Nghiệm thu quyền và thay đổi sau cutoff

R1 tại S có 1000/C01=80, toàn công ty 1000=120 và hai công ty=180. Sau R1 có K7 credit memo −10 thuộc 1000/C01, đúng ledger/kỳ/VND. U-A được xem 1000 và chi tiết; U-AGG chỉ được xem aggregate 1000/C01; U-0 không có quyền dữ liệu. Lần T của U-A sau K7 có năm khóa, revenue 70; S còn 80. U-AGG mở được danh sách năm khóa khi dùng direct link. U-0 bị chặn.

Viết quyết định nghiệm thu, tách vấn đề số liệu và quyền. Đề xuất tối thiểu bốn ca kiểm lại với đầu vào/kỳ vọng cụ thể, đồng thời bảo toàn bằng chứng R1.

## 10. Câu hỏi tự kiểm tra

1. Vì sao cùng semantic object/action chưa đủ để kết luận mọi người được mở cùng đích và cùng dữ liệu?
2. Selection variant khác một danh sách tham số đơn ở điểm nào có ý nghĩa với đối chiếu?
3. Một ô nguồn 80 và đích FI −80 có nhất thiết là lỗi? Điều gì phải được chứng minh?
4. Vì sao K3/K4 tổng bằng 0 vẫn cần xuất hiện trong tập chi tiết của case?
5. Trở về nguồn thấy filter cũ có bảo đảm đang xem lại cùng bản số liệu trước điều hướng không?

## 11. Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành</summary>

**Bài 1.** Bảng mẫu sau là checklist bằng chứng, chưa phải biên bản PASS:

| Mục | Nguồn / hợp đồng | Đích cần dùng | Bằng chứng và kỳ vọng |
|---|---|---|---|
| App đích | Đúng cặp S/T đã chọn | T thực tế theo role | Định danh app/query và mapping, không chỉ tên màn hình |
| Công ty |1000|1000, không giữ default 2000|Filter hữu hiệu và không K6|
| Khách hàng |C01|C01|Đích hỗ trợ/áp dụng trường; không K5|
| Thời gian |Posting Date 1–30/11/2026|Đúng vai trò ngày và hai biên|K4 được lấy, X-DATE bị loại|
| Ledger |0L|0L|Không X-LEDGER; đọc query/filter hữu hiệu|
| Trạng thái/tài khoản |Posted, REV|Cùng phạm vi|Đối chiếu nguồn không gồm parked hoặc tài khoản khác|
| Tiền tệ/đơn vị |VND, triệu|VND; scale được mô tả|Không trộn USD, không nhầm 80 với 80.000.000|
| Dấu |Revenue 80|FI −80, cầu nối đổi dấu|Mỗi dòng và tổng khớp, credit memo vẫn đóng góp −20|
| Grain/tập khóa |Bốn dòng REV|K1–K4, bốn khóa|Danh sách và số khóa được phép xem|
| Quyền/mốc |Tài khoản thử, bản R1|Cùng scope/mốc hoặc có cầu nối|Run ID, thời điểm, ca âm tính|

Chưa thể nói “khách hàng được truyền đúng”, “default 2000 đã bị thay” hoặc “đối chiếu hoàn tất” nếu chưa xác minh filter hữu hiệu và tập chứng từ. Payload có C01 nhưng T không tiếp nhận cũng chưa đạt.

**Bài 2.** Không đạt. Kết quả chỉ có hai trong bốn khóa, thiếu hai biến động đã posted trong phạm vi dù net vẫn 80. Kiểm tra: (1) so tập khóa kỳ vọng với tập đích để xác định K3/K4 thiếu; (2) kiểm tra quy tắc đích về reversal/status và context để tìm vì sao cặp bị lọc. Chấp nhận sau khi đúng bốn khóa, bốn dòng ở grain đã chốt, các đóng góp +100/−20/+50/−50, tổng 80 và filter/quyền phù hợp. Nếu nghiệp vụ đích cố ý hiển thị một góc nhìn khác thì phải đổi đường drill-down hoặc có cầu nối được duyệt, không đổi tiêu chí âm thầm.

**Bài 3.**

| Kết quả | Giả thuyết cần kiểm | Bằng chứng | Kỳ vọng |
|---|---|---|---|
| R-A 110 | Sai vai trò ngày hoặc interval | X-DATE xuất hiện; so field/date role thực tế | Theo Posting Date tháng 11 chỉ K1–K4, revenue 80 |
| R-B −80 | Khác lớp dấu, chưa đủ căn cứ là lỗi | Xác nhận cột FI debit +/credit − và phép revenue=−FI | FI vẫn −80; diễn giải revenue 80, không dùng ABS từng dòng |
| R-C 95 | Bỏ hoặc đổi ledger 0L | X-LEDGER hiện trong tập đích; so tham số và filter | Chỉ 0L, bốn khóa, revenue 80 |

Đổi dấu R-A không loại X-DATE; chỉnh filter R-B để tìm +80 cũng không cần nếu cột đang đúng dấu FI. Cần xử lý đúng tầng gây khác biệt.

**Bài 4.** Chưa nghiệm thu toàn bộ. Chênh lệch 80→70 có thể hợp lệ vì K7: cần chứng minh mốc, posted status và cập nhật cùng scope, không xóa K7. U-AGG thấy khóa/dòng qua direct link là lỗi quyền phải chặn phát hành dù U-0 đã bị chặn và số 70 đúng.

| Ca kiểm lại | Đầu vào | Kết quả kỳ vọng |
|---|---|---|
| Đồng mốc mới |U-A, sau K7, cùng 1000/C01, kỳ/ledger/VND|S và T đều 70; T có K1–K4/K7, FI −70|
| Đối chiếu phạm vi |U-A sau K7, tổng 1000 rồi ô C01|Công ty 110; C01=70, C02=40; không lộ công ty 2000|
| Chặn chi tiết |U-AGG mở link và direct link|Chỉ aggregate được duyệt, không khóa/dòng; nếu được xem bản mới thì aggregate 70|
| Từ chối ngoài quyền |U-0 mở nguồn/đích trực tiếp|Không lộ tổng 70/170 hoặc tập khóa; từ chối/không dữ liệu đúng thiết kế|
| Hồi quy mốc R1 |Bằng chứng R1, không ghi đè|Giữ 80/120/180 và mô tả K7 làm bản mới 70/110/170; nếu không tái hiện được thì ghi rõ giới hạn|

Phần sửa quyền cần bằng chứng thực thi tại đích/backend và xác nhận của người phụ trách quyền. Không lấy việc ẩn link làm đủ bằng chứng rằng direct link đã an toàn.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra</summary>

**Câu 1.** Intent là ý định logic. Target mapping/nội dung theo vai trò có thể dẫn đến đích thực tế khác nhau; quyền chạy app và quyền dữ liệu còn phải được thực thi riêng. Vì vậy cần bằng chứng trên tài khoản đại diện, không chỉ trên admin.

**Câu 2.** Nó có thể chuyển tham số và lựa chọn phức hợp như tập giá trị, khoảng hoặc loại trừ theo hợp đồng được hỗ trợ. Mất một phần giới hạn có thể thay tập chứng từ; tên tham số/giá trị đơn không đủ mô tả mọi ngữ cảnh.

**Câu 3.** Không nhất thiết. Phải chứng minh cùng tập dòng, cùng vai trò tiền/đơn vị và quy tắc revenue=−FI đúng loại tài khoản. Đối chiếu cả đóng góp từng dòng để không che lỗi bằng trị tuyệt đối.

**Câu 4.** Chúng là các dòng posted hợp lệ trong scope và giữ dấu vết phát sinh/đảo. Bỏ cả cặp làm tổng tình cờ đúng nhưng sai tính đầy đủ, truy nguồn và các phân tích chi tiết tiếp theo.

**Câu 5.** Không. Filter/trạng thái giao diện có thể được giữ nhưng dữ liệu đã thay đổi hoặc kết quả cũ chưa làm mới. Cần run/mốc dữ liệu và cầu nối thay đổi để phân biệt R1 với lần chạy mới.

</details>

## 12. Checklist nghiệm thu đường điều hướng

- [ ] Đã ghi đúng edition/release, system/client và định danh app nguồn/đích thực tế.
- [ ] Điểm bấm và intent/target mapping đã được xác minh cho tài khoản đại diện.
- [ ] Đã lưu các filter/biến hữu hiệu, lựa chọn ô và phần context thực sự được gửi.
- [ ] Mỗi trường có nghĩa nghiệp vụ, mapping đích và bằng chứng tiếp nhận rõ ràng.
- [ ] Kỳ, loại ngày, ledger, trạng thái, tiền tệ và đơn vị ở đích khớp hợp đồng.
- [ ] Đã kiểm default cá nhân/biến thể cũ và xác nhận đích chạy context mới.
- [ ] Tập khóa, số dòng, phân nhóm và tổng đã được so ở grain phù hợp.
- [ ] Đã kiểm riêng cặp đảo net 0 và từng tác động dấu, không chỉ net cuối.
- [ ] Quyền tổng hợp, quyền chi tiết và mở chứng từ có ca dương/âm tính được phê duyệt.
- [ ] Đã thử direct link trong scope cho phép; không dùng URL/filter làm hàng rào quyền.
- [ ] Thay đổi sau cutoff và hành vi quay lại nguồn có bằng chứng, không ghi đè bản công bố cũ.
- [ ] Biên bản nêu đạt/chưa đạt, phần chưa kiểm, owner và bằng chứng không lộ dữ liệu ngoài quyền.

## 13. Ghi nhớ

Một đường điều hướng có giá trị nghiệp vụ khi nó giữ được **ý nghĩa câu hỏi, phạm vi và quyền**, rồi giải thích được ô số bằng chứng từ hoặc một cầu nối đã duyệt. Đúng app nhưng sai context, đúng tổng nhưng thiếu dòng, hoặc đúng số nhưng lộ dữ liệu đều chưa đạt.

## Tài liệu tham khảo

1. [SAP Fiori Launchpad — Intent-Based Navigation](https://help.sap.com/docs/ABAP_PLATFORM_NEW/a7b390faab1140c087b8926571e942b7/bd8ae3d327ab4541bcce8e7353c046fc.html): tra intent, phân giải target mapping và quan hệ với nội dung theo vai trò; chọn phiên bản tương ứng hệ triển khai.
2. [SAP Fiori Launchpad — Selection Variants](https://help.sap.com/docs/ABAP_PLATFORM_NEW/a7b390faab1140c087b8926571e942b7/6dbcc74e162b40a38bb64a2b56d4d6fd.html): hợp đồng tham số/lựa chọn phức hợp và tên trường ngữ nghĩa; không coi YAML của case là payload của chuẩn này.
3. [SAPUI5 — Navigation to an App (Inbound Navigation)](https://help.sap.com/docs/SAPUI5/3f47ec0c79a547aeaa23090b74c9520c/c337d8bde8c544598969c8e4edaab262.html): xử lý context vào, filter/default và khác biệt tính năng theo mẫu; trang được kiểm chứng ở nhánh 1.120, cần đối chiếu phiên bản tenant.
4. [SAP Fiori Launchpad — Maintaining Parameters](https://help.sap.com/docs/ABAP_PLATFORM_NEW/a7b390faab1140c087b8926571e942b7/ca1593cc9dc34c3fa302887312a9def1.html): tham số bắt buộc/tùy chọn, default, tên tham số đích và cách cấu hình tham số bổ sung, không thay thế kiểm thử filter thực tế.
5. [SAP S/4HANA Cloud Public Edition — Authorization Model](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/b9fd81647cdf45f5ad462a50222c2caa.html): phân biệt launchpad artifacts, IAM app, business role và quyền dữ liệu; phạm vi Public Edition, không suy cùng cấu hình cho mọi deployment.
6. [SAP S/4HANA Cloud — Navigating to and from Other Apps](https://help.sap.com/docs/SAP_S4HANA_CLOUD/90c07e91c7a64f328be3fd6b48955b13/ee305cbcd87e410a8b62d716dc0a32d9.html): ví dụ review booklet của Group Reporting 2608, cách chuyển context và cảnh báo số liệu lệch khi context không được truyền đủ; không khái quát hành vi này cho mọi app phân tích.
