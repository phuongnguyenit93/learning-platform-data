# Lưu biến thể lọc để tái hiện kết quả đối chiếu

> Biến thể lọc giúp gọi lại cách chọn dữ liệu, nhưng tên biến thể giống nhau không chứng minh hai lần chạy có cùng phạm vi hữu hiệu hoặc cùng dữ liệu. Muốn tái hiện một số đối chiếu, phải đi từ điều kiện đã lưu đến lần thực thi, quyền người dùng và bằng chứng nguồn tương ứng; không coi biến thể là bản chụp số liệu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt biến thể lọc, cấu hình trình bày, ngữ cảnh điều hướng và hồ sơ kết quả của một lần chạy.
- Lập hợp đồng biến thể ghi đủ trường ngày, toán tử, công ty, sổ, tiền tệ, trạng thái và các điều kiện loại trừ.
- Kiểm chứng thao tác lưu–mở lại–thực thi bằng phạm vi hữu hiệu và tập chứng từ, thay vì chỉ nhìn tên view.
- Giải thích chênh lệch giữa hai lần chạy do ngày tương đối, dữ liệu đến muộn, quyền hoặc ngữ cảnh điều hướng.
- Bàn giao một hồ sơ đối chiếu có phiên bản, bằng chứng và ca thử âm tính mà không mở rộng quyền đọc dữ liệu.

## 1. Biến thể giữ điều kiện, không thay hồ sơ đối chiếu

Trong giao diện SAP, người dùng có thể gặp các tên như view, variant, bộ chọn đã lưu hoặc biến thể báo cáo. Không nên suy ra chúng đều lưu cùng một loại trạng thái. Phải xác định ứng dụng, công nghệ giao diện, edition và release đang dùng trước khi viết hướng dẫn thao tác.

Với các ứng dụng multidimensional data grid thuộc phạm vi tài liệu SAP tương ứng, người dùng có thể lưu thiết lập filter bar và bố cục trang thành view. Với SAP Fiori elements, tài liệu phân biệt biến thể cấp control với biến thể cấp page; loại cấp page có thể bao gồm thêm cấu hình bảng, biểu đồ, sắp xếp và nhóm. Đây là đặc tính của từng cơ chế, không phải cam kết rằng mọi báo cáo SAP đều lưu mọi trạng thái đó.

| Thành phần | Giúp làm gì? | Không được tự suy ra |
|---|---|---|
| Biến thể lọc | Gọi lại điều kiện lựa chọn đã lưu trong phạm vi ứng dụng hỗ trợ | Cùng tên thì chắc chắn cùng tập dữ liệu |
| Biến thể bảng hoặc bố cục | Gọi lại cột, sắp xếp, nhóm hoặc cấu hình hiển thị được hỗ trợ | Cột bị ẩn thì điều kiện của cột đó bị bỏ |
| Mặc định người dùng | Giảm thao tác khi mở ứng dụng | Được ưu tiên trong mọi cách điều hướng |
| Ngữ cảnh điều hướng | Truyền phạm vi từ nguồn điều hướng vào ứng dụng đích | Chỉ thay cách hiển thị, không thay lựa chọn |
| Hồ sơ lần chạy | Ghi điều kiện thực tế, thời điểm, người chạy, số kiểm soát và kết luận | Có thể thay thế bằng tên biến thể hoặc một ảnh tổng |
| Bản kết quả đã lưu được phép | Giữ bằng chứng đã công bố theo quy định lưu trữ | Tự có sẵn chỉ vì người dùng bấm Save View |

Một biến thể tên `REV_NOV_0L_VND` có thể mở đúng tháng 11, nhưng người dùng vẫn vừa thêm điều kiện loại một công ty. Nó cũng có thể chạy đúng điều kiện đó trên dữ liệu đã thay đổi. Hai tình huống cần hai cách xử lý khác nhau: tình huống đầu kiểm tra trạng thái lựa chọn, tình huống sau đối chiếu phiên bản dữ liệu.

**Sản phẩm cần bàn giao** của bài này là một gói gồm: định danh ứng dụng, biến thể đã lưu, bản ghi phạm vi hữu hiệu sau mở lại, hồ sơ lần chạy và tập số kiểm soát. Không yêu cầu viết code quản lý variant hoặc thay cấu hình hệ thống.

## 2. Mô tả phạm vi theo trường và toán tử, không theo nhãn

### 2.1. Ghi rõ một điều kiện có nghĩa gì

Câu “chọn tháng 11, công ty A và B” còn thiếu nhiều thông tin. Tháng theo ngày chứng từ, ngày hạch toán, ngày tạo hay kỳ tài chính? Công ty A/B là company code hay tên một cấp tổ chức khác? Số tiền theo loại tiền nào? Báo cáo phản ánh phát sinh hay số dư tại ngày chốt?

Một dòng hợp đồng điều kiện cần có:

| Thuộc tính | Ví dụ trong bài | Điểm cần kiểm chứng |
|---|---|---|
| Trường/ngữ nghĩa | Posting Date của dòng kế toán | Không thay bằng Document Date vì nhãn cùng có chữ “ngày” |
| Toán tử và giá trị | Khoảng ngày 01/11/2026 đến hết 30/11/2026 | Cách hiểu ngày cuối và kiểu dữ liệu của trường |
| Tập bao gồm | Company Code A, B | Mã nguồn và tổ chức được phê duyệt |
| Tập loại trừ | Không có trong baseline | Có điều kiện loại trừ còn sót hay không |
| Ngữ cảnh | Sổ 0L; loại tiền và đơn vị đã chốt | Không trộn ledger hoặc loại tiền |
| Nguồn điều kiện | Giá trị cố định lưu trong view | Có bị thay bởi mặc định hoặc điều hướng không |
| Khả năng nhìn thấy | Kiểm tra cả vùng lọc và phần điều kiện chi tiết | Đừng kết luận từ các trường đang hiện trên một hàng |

Ở mức mô hình hóa, có thể biểu diễn phạm vi bài toán như sau:

```text
Dòng hợp lệ =
  đúng hệ nguồn và client đã xác minh
  AND company code thuộc tập được chọn
  AND đúng ledger và loại tiền
  AND đúng đối tượng đo/trạng thái ghi sổ
  AND ngày nghiệp vụ thỏa khoảng đã chốt
  AND không thuộc các điều kiện loại trừ đã duyệt
  AND thuộc phạm vi người dùng được phép đọc
```

Đây là hợp đồng nghiệp vụ để so với ứng dụng, không phải câu khẳng định mọi điều kiện đều có thể hoặc cần nhập trực tiếp trên filter bar. Hệ nguồn có thể cố định bởi kết nối; trạng thái có thể nằm trong query; quyền được áp ở tầng dữ liệu. Hồ sơ phải ghi lớp thực thi của mỗi điều kiện.

### 2.2. Điều kiện tĩnh và điều kiện tương đối

- **Tĩnh:** một cặp ngày hoặc một kỳ đã xác định. Phù hợp để chạy lại phạm vi của biên bản đối chiếu.
- **Tương đối:** Today, Yesterday, Last Month hoặc một hàm ngày mà ứng dụng hỗ trợ. Phù hợp cho công việc lặp lại theo thời gian hiện tại.
- **Suy dẫn:** giá trị được xác định từ biến khác, ngữ cảnh hoặc cấu hình. Phải ghi cả đầu vào và giá trị đã giải ra khi chạy.

Ví dụ, `Last Month` được dùng ngày 05/12/2026 có thể chỉ tháng 11; mở lại ngày 05/01/2027 sẽ chỉ tháng 12 theo cách hiểu của chức năng đó. Nó không sai vì đã “quên” tháng 11: người dùng đã lưu một quy tắc chuyển động, không lưu một kỳ cố định.

Tài liệu SAP mô tả dynamic date range cho những ứng dụng có hỗ trợ, không cho phép giả định mọi trường ngày hoặc mọi report đều nhận cùng bộ toán tử. Khi dùng trường timestamp, phải kiểm chứng thêm múi giờ và biên khoảng. Khi dùng kỳ tài chính, ghi fiscal year variant và kỳ, không thay bằng tháng lịch bằng thói quen.

### 2.3. Bộ lọc hiển thị khác phạm vi hữu hiệu

Một kiểm tra cần bao gồm cả:

1. Giá trị trong biến/query prompt, gồm giá trị bắt buộc và suy dẫn.
2. Điều kiện trên filter bar, bao gồm các trường bổ sung và điều kiện loại trừ.
3. Bộ lọc trong vùng bảng/biểu đồ, phân cấp hoặc lựa chọn tương tác nếu có.
4. Ngữ cảnh truyền vào từ tile, link hoặc ứng dụng nguồn.
5. Quy tắc cố định của provider và quyền dữ liệu.

Không nên viết một thứ tự ưu tiên chung cho tất cả giao diện. Riêng với SAP Fiori elements thuộc tài liệu variant management được dẫn ở cuối bài, ngữ cảnh điều hướng đến có thể ghi đè giá trị filter của biến thể mặc định. Vì vậy, **đường vào ứng dụng là một phần của ca tái hiện**, không chỉ là chi tiết tiện dụng.

## 3. Quy trình lưu và mở lại có thể nghiệm thu

### 3.1. Kiểm tra khả năng của đúng ứng dụng

Ghi nhận edition, release, ứng dụng/ID, query/provider khi cần, loại biến thể và hướng dẫn đúng phiên bản. Tên nút có thể là Save As, Save View, Save/Manage Views hoặc tên tương ứng khác. Chỉ làm theo chức năng thực tế đang có.

Phải phân biệt rõ các tùy chọn nếu ứng dụng cung cấp:

- Đặt làm mặc định: lựa chọn ban đầu trong ngữ cảnh được hỗ trợ.
- Chạy khi chọn/mở: có tự thực thi query hay còn phải bấm Go/Run.
- Private/public hoặc chia sẻ: ai được tìm và dùng thiết lập.
- Bảo vệ/chỉnh sửa: ai được thay đổi định nghĩa, nếu chức năng này được hỗ trợ.

Không áp dụng hướng dẫn public/transport của một ứng dụng chuyên biệt cho mọi ứng dụng khác. Không tự thay mặc định toàn cục hoặc chia sẻ biến thể để “giúp đồng nghiệp” khi chưa được phép.

### 3.2. Tạo biến thể ứng viên

1. Mở ứng dụng theo đường vào đã chọn cho baseline.
2. Xem trạng thái ban đầu; xác minh không có ngữ cảnh điều hướng hoặc điều kiện cũ ngoài dự kiến.
3. Nhập đầy đủ giá trị bắt buộc và phạm vi đã chốt, kiểm tra đơn vị và loại tiền.
4. Thực thi báo cáo và xem trạng thái hoàn tất, không chỉ thấy bảng có số.
5. Đối chiếu điều kiện hữu hiệu với hợp đồng; nếu có khoảng trống, chưa lưu nó như biến thể đã nghiệm thu.
6. Dùng chức năng lưu mới phù hợp. Đặt tên dễ nhận diện; ghi định danh ổn định nếu ứng dụng cung cấp.
7. Ghi lại chủ sở hữu, chế độ chia sẻ, mặc định và tự chạy. Tên không thay cho các thuộc tính này.

Tên mẫu nội bộ có thể là `REV_POST_2026M11_0L_VND_v1`. Đây chỉ là quy ước dự án, không phải cú pháp variant bắt buộc của SAP. Không nhét thông tin nhạy cảm hoặc nội dung chứng từ vào tên public.

### 3.3. Chứng minh đã lưu đúng

- Rời khỏi ngữ cảnh đang sửa rồi mở lại theo cách ứng dụng hỗ trợ, chọn đúng biến thể đã lưu.
- So từng điều kiện có ý nghĩa, kể cả loại trừ, mặc định và giá trị ngày đã giải ra.
- Xác minh đang là trạng thái sạch theo cơ chế ứng dụng. Một số giao diện dùng dấu `*` cho trạng thái thay đổi; không coi ký hiệu này là chung cho mọi app.
- Nếu chưa tự chạy, thực thi rõ ràng và chờ kết thúc. Lưu tên biến thể không phải bằng chứng query mới đã chạy.
- Kiểm tra số dòng/tập khóa, số theo công ty và tổng trên cùng ngữ nghĩa.
- Lặp lại sau khi mở mới và trên một tài khoản đại diện khác nếu biến thể được chia sẻ trong phạm vi đã duyệt.

Nếu kết quả vẫn là bảng của lần chạy trước, phải phân biệt “đã nạp điều kiện” với “đã thực thi điều kiện”. Nếu báo cáo lỗi hoặc chưa hoàn tất, không ghi số đang hiện như kết quả mới. Lưu bằng chứng phù hợp chính sách: mã lần chạy nếu có, thời gian, điều kiện và kết quả được phép lưu.

## 4. Hồ sơ biến thể và hồ sơ lần chạy

Tách **định nghĩa có thể tái sử dụng** khỏi **sự kiện đã chạy**. Một biến thể có thể được dùng nhiều lần; mỗi lần chạy cần một bản ghi riêng nếu dùng làm bằng chứng đối chiếu.

| Hồ sơ định nghĩa | Hồ sơ lần chạy |
|---|---|
| Mã nghiệp vụ của biến thể, tên/ID thực tế | Mã lần chạy hoặc mã biên bản |
| Ứng dụng, edition, release đã xác minh | Hệ thống thực thi, thời gian bắt đầu/kết thúc |
| Điều kiện cố định và quy tắc ngày | Giá trị hữu hiệu sau giải ngày/điều hướng |
| Chủ sở hữu, người duyệt, quyền sửa | Người dùng thử và phạm vi quyền đã duyệt |
| Mặc định/tự chạy/chia sẻ | Trạng thái thực thi và dấu mốc dữ liệu quan sát được |
| Phiên bản và lý do thay đổi | Số khóa, số theo công ty, tổng và ngoại lệ |
| Trường nào không được biến thể lưu | Nơi tham chiếu bằng chứng nguồn/kết quả và kết luận |

Mẫu dưới là hồ sơ dự án minh họa, không phải tệp import của SAP:

```yaml
variant_contract:
  id: VC-REV-2026M11-01
  version: 1
  objective: Doi chieu phat sinh doanh thu da ghi so thang 11
  application: APP-REV-TEST
  application_label_is_fictional: true
  app_release_evidence: APP-VERIFY-01
  date_basis: PostingDate
  date_mode: fixed
  date_from: '2026-11-01'
  date_to: '2026-11-30'
  company_codes: ['A', 'B']
  ledger: '0L'
  currency_context: CompanyCodeCurrency_VND
  revenue_sign: positive_revenue_negative_reduction
  selection_exclusions: []
  owner: REPORT_OWNER
  sharing: private_candidate
  run_on_selection: verify_in_actual_app
  non_persisted_context: authorization_and_observed_data_state
run_evidence:
  id: REC-R1
  contract_version: 1
  user_scope: U-AB
  execution_observed_at: '2026-12-02T09:00:00+07:00'
  effective_selection_checked: true
  source_observation: SRC-R1
  result_state: completed
  unique_revenue_keys: 5
  expected_A_million_VND: 130
  expected_B_million_VND: 70
  expected_total_million_VND: 200
  approval_state: expected_fixture_not_tenant_measurement
```

Không ghi “trạng thái dữ liệu lúc 09:00” chỉ từ đồng hồ màn hình. Phải có bằng chứng tương ứng từ nguồn hoặc quy trình chốt. Một nguồn live không có khả năng truy vấn lịch sử theo thời gian hệ thống thì không thể tự quay về một lần quan sát cũ bằng cách chọn lại variant. Cần dùng bản bằng chứng đã giữ hợp lệ, nguồn lịch sử được hỗ trợ hoặc biên bản giải thích chênh lệch.

## 5. Sản phẩm mẫu: cùng biến thể nhưng 200 trở thành 212

### 5.1. Đầu bài và phạm vi đã xác nhận

Nhóm tài chính cần đối chiếu **phát sinh doanh thu đã ghi sổ** trong tháng 11/2026 theo Posting Date, company code A/B, ledger 0L, số tiền theo đồng tiền công ty là VND. Dấu trong bảng đã chuẩn hóa theo hợp đồng: doanh thu dương, khoản giảm doanh thu âm. Chỉ các dòng thuộc chỉ tiêu doanh thu được xét, không cộng mọi tài khoản của một bút toán cân bằng.

Tên `APP-REV-TEST`, các mã R01–R10 và tên người dùng sau đây đều là giả lập học tập. Chúng không phải SAP App ID hoặc khóa chứng từ có thể dùng trực tiếp. Khi triển khai phải giữ khóa nguồn đầy đủ, chẳng hạn hệ nguồn, client, công ty, năm, số chứng từ và dòng phù hợp đối tượng thực tế.

| Khóa giả lập | Công ty | Posting Date | Document Date | Ledger | Trạng thái | Số tiền triệu VND | Có trong quan sát R1? |
|---|---|---|---|---|---|---:|---|
| R01 | A | 02/11/2026 | 31/10/2026 | 0L | Posted | +100 | Có |
| R02 | A | 15/11/2026 | 15/11/2026 | 0L | Posted | +50 | Có |
| R03 | A | 20/11/2026 | 20/11/2026 | 0L | Posted | −20 | Có |
| R04 | B | 03/11/2026 | 03/11/2026 | 0L | Posted | +80 | Có |
| R05 | B | 26/11/2026 | 26/11/2026 | 0L | Posted | −10 | Có |
| R06 | A | 01/12/2026 | 30/11/2026 | 0L | Posted | −15 | Có, ngoài kỳ Posting Date |
| R07 | A | 30/11/2026 | 30/11/2026 | 0L | Posted | +12 | Chưa; chỉ xuất hiện trong R2 |
| R08 | A | 18/11/2026 | 18/11/2026 | 0L | Parked | +30 | Có, nhưng không thuộc actual đã ghi sổ |
| R09 | A | 10/11/2026 | 10/11/2026 | 2L | Posted | +7 | Có, ngoài ledger |
| R10 | B | 31/10/2026 | 31/10/2026 | 0L | Posted | +40 | Có, ngoài kỳ |

R1 là quan sát được lưu của bộ mẫu lúc 09:00 ngày 02/12. R2 là quan sát lúc 09:00 ngày 04/12, đã có thêm R07; mọi dòng khác không đổi. Hai quan sát là dữ kiện của ca thử, không khẳng định hệ SAP cụ thể hỗ trợ một lệnh `AS OF` để tái tạo chúng.

### 5.2. Baseline được nghiệm thu

Biến thể cố định `REV_POST_2026M11_0L_VND_v1` được lưu và mở lại đúng điều kiện; tài khoản U-AB được cấp phạm vi A/B. Kết quả R1 phải có năm khóa R01–R05:

```text
A = 100 + 50 - 20 = 130 triệu VND
B = 80 - 10       =  70 triệu VND
Tổng              = 200 triệu VND
Số khóa doanh thu = 5
```

Hồ sơ SRC-R1 và REC-R1 ghi phạm vi nguồn, điều kiện hữu hiệu, tập khóa và số kiểm soát. Người có trách nhiệm xác nhận kết quả kỳ vọng trước khi dùng nó để kiểm tra ứng dụng. Không dùng chính bảng ứng dụng làm cả giá trị thực tế lẫn đáp án độc lập.

### 5.3. Mở lại cùng biến thể vào R2

Người dùng mở lại biến thể đúng cách, kiểm tra điều kiện và thực thi thành công. Lúc này R07 đã xuất hiện, vẫn đúng ngày hạch toán tháng 11:

| Số kiểm soát | R1 | R2 | Chênh lệch |
|---|---:|---:|---:|
| Số khóa doanh thu | 5 | 6 | +1 |
| A | 130 | 142 | +12 |
| B | 70 | 70 | 0 |
| Tổng | 200 | 212 | +12 |

Kết luận đúng là **cùng lựa chọn, dữ liệu nguồn đã thay đổi** sau bản quan sát R1. Không sửa bộ lọc để loại riêng R07 cho tổng quay về 200, và không ghi đè biên bản R1 bằng R2. Tạo hồ sơ R2 tham chiếu khóa đến muộn, người xác nhận và quyết định công bố lại hoặc giữ bản cũ theo quy trình đã duyệt.

Nếu ứng dụng chỉ cung cấp trạng thái hiện tại, để chứng minh R1 phải dùng bằng chứng SRC-R1/REC-R1 được lưu hợp lệ. Variant v1 vẫn có ích để xác minh phạm vi, nhưng không tự giữ năm khóa cũ.

### 5.4. Ba quyết định thiết kế

1. **Dùng ngày cố định cho baseline đối chiếu.** Nó giữ ổn định phạm vi tháng 11 khi đồng nghiệp mở vào tháng sau. Một biến thể tác nghiệp dùng Last Month được lưu riêng, không dùng thay hồ sơ baseline.
2. **Tách hợp đồng lựa chọn khỏi bản quan sát.** Cùng v1 có thể sinh REC-R1 và REC-R2. Nhờ vậy chênh lệch +12 không bị nhầm là lỗi lưu view; cũng không giả định dữ liệu live được đóng băng.
3. **Lưu khóa và phân bổ A/B, không chỉ tổng.** Tổng đúng không chứng minh đúng công ty, dấu hoặc quyền. Người đối chiếu có thể xác định R07 thuộc A và giải thích chính xác biến động 130→142.

### 5.5. Các nhánh sai phải thử độc lập

| Ca thử tại R2 | Kết quả hoặc dấu hiệu | Kết luận cần đưa ra |
|---|---|---|
| Đổi nhầm sang Document Date tháng 11 | A = 50 − 20 − 15 + 12 = 27; B = 70; tổng 97 | Không còn cùng hợp đồng ngày; không giải thích 97 bằng nhập muộn |
| Bỏ điều kiện ledger, giữ các điều kiện khác | Tổng 212 + 7 = 219 | R09 lọt phạm vi; truy lại điều kiện ledger ở lớp thực thi |
| Cộng Parked vào actual, giữ các điều kiện khác | Tổng 212 + 30 = 242 | R08 không đúng chỉ tiêu đã ghi sổ; variant không thay quy tắc trạng thái |
| Tài khoản chỉ được A | 142 với bốn khóa R01/R02/R03/R07 | Không dùng tổng 212 để kết luận tài khoản này thiếu dữ liệu |
| Nạp điều kiện nhưng chưa chạy query mới | Chưa có kết quả thực thi R2 đáng tin | Không gọi số đang hiện là kết quả R2 |
| Last Month mở ngày 05/01/2027 | Tháng 12 theo quy tắc ca thử; −15 | Đó là biến thể tác nghiệp tương đối, không phải baseline tháng 11 |

Các ca này là những thay đổi riêng rẽ từ baseline; không cộng 7, 30 và tác động đổi ngày thành một ca lỗi hỗn hợp nếu chưa có mục tiêu thử riêng.

### 5.6. Chia sẻ lựa chọn không chia sẻ quyền

Giả sử biến thể được chia sẻ hợp lệ, các kết quả R2 phải theo ma trận quyền:

| Người dùng | Quyền dữ liệu đã duyệt | Kết quả mong đợi |
|---|---|---|
| U-A | Chỉ A | A = 142; không lộ dòng hoặc tổng của B |
| U-B | Chỉ B | B = 70; không lộ dòng A |
| U-AB | A và B | A/B = 142/70; tổng 212; sáu khóa |
| U-0 | Không có quyền với tập được bảo vệ | Không lộ chi tiết hoặc số tổng 212 qua bảng, biểu đồ hay xuất dữ liệu |

Đây là yêu cầu nghiệm thu giả định, không phải khẳng định tên role như trên đủ để cấu hình SAP. Tài khoản thực tế phải được người quản trị quyền cho phép dùng trong kiểm thử. Biến thể public không tự cấp quyền dữ liệu; ngược lại, không được xuất một bảng đầy đủ của U-AB cho U-A chỉ để họ “so lại cùng số”.

### 5.7. Luồng ra quyết định

```mermaid
flowchart TD
    A["Chọn đúng ứng dụng và variant"] --> B["Mở lại và ghi điều kiện hữu hiệu"]
    B --> C{"Ngày, công ty, ledger và ngữ cảnh đúng?"}
    C -->|"Không"| D["Xử lý khác biệt lựa chọn hoặc điều hướng"]
    C -->|"Có"| E["Thực thi và xác minh hoàn tất"]
    E --> F{"Cùng phạm vi quyền và dữ liệu quan sát?"}
    F -->|"Không"| G["Tách ca quyền hoặc phiên bản dữ liệu"]
    F -->|"Có"| H["So khóa, A/B và tổng"]
    G --> I["Lập biên bản chênh lệch, không sửa số"]
    H --> J{"Đạt tiêu chí đối chiếu?"}
    J -->|"Có"| K["Lưu bằng chứng và người xác nhận"]
    J -->|"Không"| I
```

## 6. Điều tra chênh lệch mà không phá baseline

Một hồ sơ tốt cho phép khoanh vùng trước khi đổi view hoặc hỏi đội phát triển. Có thể kiểm theo thứ tự sau:

| Kiểm tra | Bằng chứng cần xem | Hành động hợp lý |
|---|---|---|
| Đúng variant/phiên bản? | ID nếu có, tên, chủ sở hữu, ngày thay đổi, hợp đồng | Dùng đúng bản; không ghi đè bản đã chấp nhận |
| Đúng app/query/release? | Hồ sơ xác minh ứng dụng và provider | Phân loại thay đổi ứng dụng/successor trước khi so số |
| Có thay đổi chưa lưu? | Điều kiện thực tế, chỉ báo ứng dụng | Giữ lại bằng chứng trạng thái khác, mở lại bản sạch |
| Cùng đường vào? | Mở trực tiếp, tile, link, ứng dụng nguồn | So giá trị sau điều hướng, không suy từ tên mặc định |
| Cùng ngày đã giải? | Quy tắc Today/Last Month và cặp ngày thực tế | Dùng baseline cố định cho ca tái hiện lịch sử |
| Query mới đã hoàn tất? | Trạng thái chạy, thời gian, thông báo | Chạy lại có kiểm soát, không dùng bảng cũ sau lỗi |
| Cùng quyền? | Phạm vi được duyệt của tài khoản | So với expected theo tài khoản, không mượn quyền admin |
| Cùng bản dữ liệu? | Khóa mới/sửa, log hoặc bản nguồn đã giữ | Giải thích biến động, tạo bản kết quả mới |
| Tổng đúng nhưng phân bổ sai? | Số theo công ty, khóa và dòng | Tìm mapping/bộ lọc sai bù trừ nhau |

Chỉ đổi định nghĩa biến thể khi yêu cầu lựa chọn thay đổi hoặc bản cũ có lỗi đã được xác minh. Nếu số thay đổi vì dữ kiện đến muộn, không đổi định nghĩa để che chênh lệch.

Khi query được nâng cấp, trường hoặc chức năng lưu thay đổi, đánh dấu variant cần tái kiểm chứng. Bản cũ có thể còn tên nhưng mất trường cần thiết, hoặc trường mang nghĩa khác. Chạy lại bộ ca ngày, loại tiền, trạng thái, quyền và mẫu chứng từ trước khi chấp nhận bản mới. Không coi thao tác lưu thành công là kiểm thử hồi quy nghiệp vụ.

## 7. Lỗi thường gặp và cách sửa

| Sai sót/biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ ghi tên `Tháng trước` trong biên bản | Đồng nghiệp mở tháng sau chọn kỳ khác nhưng tưởng cùng baseline | Ghi toán tử tương đối và cặp ngày đã giải; tạo variant cố định cho bản đối chiếu |
| Lưu view rồi kết luận đã lưu số | R07 đến muộn làm số đổi, không còn bằng chứng bản cũ | Tách hồ sơ lựa chọn và lần chạy; giữ bằng chứng nguồn/kết quả theo quy định |
| Coi cột ẩn là điều kiện đã bị xóa | Điều kiện ẩn hoặc giá trị mặc định vẫn giới hạn dữ liệu | Kiểm điều kiện chi tiết và phạm vi hữu hiệu, không chỉ các cột đang hiển thị |
| Chọn variant nhưng không kiểm query đã chạy | Bảng cũ được ký là kết quả mới | Kiểm tự chạy/Go và trạng thái thực thi; không nghiệm thu lần lỗi/chưa xong |
| Mở từ link mà bỏ qua ngữ cảnh điều hướng | Công ty hoặc loại tiền khác bản mở trực tiếp | So điều kiện sau điều hướng, ghi đường vào trong ca tái hiện |
| Dùng một tổng để chứng minh tất cả | Sai công ty hoặc mất cặp chứng từ có thể bù nhau | So số khóa, từng công ty, dấu và tổng cùng lúc |
| Chia sẻ variant để “cấp quyền báo cáo” | Người dùng không thấy số mong muốn, hoặc bị chia sẻ tệp ngoài quyền | Tách quyền dùng thiết lập và quyền dữ liệu; thử U-A/U-AB/U-0 với expected riêng |
| Ghi đè v1 mỗi lần sửa phạm vi | Không biết biên bản cũ dùng định nghĩa nào | Tạo phiên bản mới, ghi lý do/người duyệt và giữ liên kết lịch sử |
| Đổi Posting Date thành Document Date vì tháng đều là 11 | Kết quả case R2 từ 212 thành 97, giải thích sai chênh lệch | Ghi tên kỹ thuật/ngữ nghĩa ngày, thử các chứng từ nằm hai bên biên tháng |

## 8. Bài thực hành

Mỗi bài là một tình huống độc lập. Các số tiền sau đây đều là dữ liệu giả lập, đơn vị triệu VND, không cộng sang sản phẩm mẫu ở mục 5.

### Bài 1. Biến thể cho một kỳ đã chốt

Nhóm cần đối chiếu phát sinh đã ghi sổ theo Posting Date tháng 03/2027, company code 1000/2000, ledger 0L, tiền tệ công ty VND. Người tạo lưu `Last Month`, đặt tên `REV_M03`, không ghi có tự chạy hay không. Ngày 05/04 nó cho đúng kỳ; ngày 05/05 người nhận thấy tháng 04.

Hãy lập bảng tối thiểu tám thuộc tính của một hợp đồng baseline đúng. Nêu ba kiểm tra sau mở lại để phân biệt lưu đúng điều kiện, query mới và bản dữ liệu quan sát. Quyết định có cần xóa biến thể tác nghiệp `Last Month` không, và vì sao.

### Bài 2. Cùng lựa chọn, số thay đổi

Một variant cố định chọn Posting Date tháng 11, A/B, ledger 0L, dòng doanh thu đã posted, VND. Quan sát S1 có ba dòng A+90, A−10, B+60; S2 có thêm A+5 cùng phạm vi. Định nghĩa variant, ba dòng cũ và quyền không thay đổi. U-AB được A/B, U-A chỉ A.

Lập bảng số khóa, A, B, tổng của S1/S2; ghi expected của U-A tại S2. Nêu kết luận chênh lệch và tối thiểu hai bằng chứng cần lưu. Có được loại A+5 để khôi phục tổng cũ mà không thay yêu cầu không?

### Bài 3. Tên mặc định giống nhau nhưng đường vào khác

Một ca kiểm chứng thuộc SAP Fiori elements có variant mặc định chọn A/B. Tập dữ liệu gồm A+100, A−20, B+50, B−5, đều hợp lệ và cùng kỳ/ledger/tiền tệ. U-AB có A/B; U-A chỉ A. Ca mở trực tiếp đã xác minh giữ A/B. Ca mở từ một ứng dụng nguồn đã xác minh truyền filter công ty B, thay lựa chọn công ty trong ngữ cảnh của app đích.

Viết bảng expected cho: U-AB mở trực tiếp; U-AB mở từ nguồn; U-A mở trực tiếp. Nêu hai ca thử âm tính về quyền và một bằng chứng giúp chứng minh khác biệt do lựa chọn, không do dữ liệu bị mất. Không giả định U-A tự được đọc B khi dùng link.

### Bài 4. Thay đổi định nghĩa sau đối chiếu

Variant v1 đã nghiệm thu Posting Date tháng 11, A/B, 0L; kết quả lưu hợp lệ là A=80/B=60/tổng 140. Đề xuất v2 đổi sang Document Date tháng 11 để trả lời một câu hỏi khác. Tập ngày chứng từ được kiểm chứng cho kết quả A=65/B=60/tổng 125. Một nhân viên muốn ghi đè v1 và thay ảnh 140 bằng 125; chưa có phê duyệt thay đổi yêu cầu. Hệ thống không có chức năng truy lại dữ liệu tại thời điểm cũ.

Lập quyết định bàn giao gồm trạng thái v1/v2, số nào thuộc câu hỏi nào, bằng chứng giữ lại và người cần xác nhận. Đề xuất ít nhất bốn ca hồi quy có đầu vào và điều kiện đạt rõ ràng. Không được bịa rằng có thể dùng variant để quay lại dữ liệu cũ.

## 9. Câu hỏi tự kiểm tra

1. Vì sao lưu cùng tên variant không đủ để tái hiện cùng kết quả đối chiếu?
2. Khi nào nên dùng ngày tương đối và khi nào cần ngày cố định? Cần ghi thêm gì khi chấp nhận kết quả từ ngày tương đối?
3. Việc public/chia sẻ một variant có chứng minh người nhận được xem cùng dữ liệu với người tạo không?
4. Người dùng đã chọn variant nhưng query mới lỗi; có thể dùng bảng số còn hiển thị làm bằng chứng lần chạy mới không?
5. Sau khi nâng cấp ứng dụng, variant vẫn mở và không báo lỗi. Vì sao vẫn cần bộ ca nghiệp vụ thay vì chỉ kiểm thao tác Save thành công?

## 10. Đáp án gợi ý

<details>
<summary>Đối chiếu bài thực hành</summary>

**Bài 1.** Một bảng baseline có thể là:

| Thuộc tính | Giá trị/quyết định |
|---|---|
| Câu hỏi | Phát sinh doanh thu đã ghi sổ tháng 03/2027 |
| Ngữ nghĩa ngày | Posting Date |
| Chế độ ngày | Cố định, không giữ Last Month cho baseline |
| Khoảng | Từ 01/03/2027 đến hết 31/03/2027 theo ngữ nghĩa trường ngày đã xác minh |
| Công ty | 1000 và 2000, có mã/nguồn đúng |
| Ledger | 0L |
| Tiền tệ/đơn vị | Company-code currency VND; đơn vị trình bày được ghi rõ |
| Đối tượng/trạng thái | Các dòng thuộc chỉ tiêu doanh thu đã posted; không cộng parked |
| Loại trừ | Ghi rõ tập loại trừ hoặc xác nhận không có |
| Ứng dụng/phiên bản | Định danh thực tế và bằng chứng app/release; không tự bịa ID |
| Chủ sở hữu/phiên bản | Người phụ trách, v1 và người xác nhận |
| Thực thi/chia sẻ | Xác minh có cần Go; private/shared theo quyền đã duyệt |

Ba kiểm tra: mở lại và so điều kiện hữu hiệu đúng tháng 03; xác nhận query mới đã hoàn tất; gắn kết quả với bản quan sát nguồn, tập khóa và số kiểm soát. Không cần xóa biến thể tác nghiệp nếu vẫn cần nó: đặt tên/phạm vi dùng khác và không viện nó làm baseline cố định. Ngày 05/05 giải Last Month thành tháng 04 là hành vi đúng của quy tắc, không chứng minh hệ thống làm mất tháng 03.

**Bài 2.**

| Quan sát | Số khóa | A | B | Tổng U-AB |
|---|---:|---:|---:|---:|
| S1 | 3 | 80 | 60 | 140 |
| S2 | 4 | 85 | 60 | 145 |
| Chênh lệch | +1 | +5 | 0 | +5 |

U-A tại S2 thấy ba dòng A và tổng 85, không được thấy B = 60 hoặc tổng 145 nếu ngoài phạm vi. Ghi biên bản mới liên kết khóa A+5, thời điểm xuất hiện/bằng chứng nguồn, điều kiện hữu hiệu và trạng thái thực thi. Chênh lệch do bản dữ liệu thêm dòng hợp lệ; không có căn cứ loại nó để ép tổng 145 về 140. Muốn chứng minh 140 phải dùng bằng chứng S1 đã giữ đúng quy định, không âm thầm thay lựa chọn.

**Bài 3.**

| Ca | Lựa chọn hữu hiệu | Expected |
|---|---|---|
| U-AB trực tiếp | A/B | A = 80, B = 45, tổng 125; bốn khóa |
| U-AB từ ứng dụng nguồn | B | 45; hai khóa B; không coi là tổng toàn A/B |
| U-A trực tiếp | Chọn A/B nhưng chỉ được đọc A | 80; hai khóa A; không lộ B |

Ca âm tính thứ nhất: U-A không đọc được dòng hoặc tổng của B qua bảng/biểu đồ/xuất dữ liệu. Ca thứ hai: tài khoản không có quyền với toàn tập được bảo vệ không nhìn được tổng 125 dù tìm thấy variant hoặc mở link. Nếu thử U-A bằng link B, hệ thống không được vượt quyền; hành vi không dữ liệu/từ chối cụ thể phải theo thiết kế app đã chốt. Lưu điều kiện sau điều hướng và tập khóa, đối chiếu với lần trực tiếp; chúng chứng minh khác biệt lựa chọn khi nguồn không đổi.

**Bài 4.** Biên bản bàn giao phải giữ tách biệt hai câu hỏi, thay vì thay ảnh 140 bằng 125:

| Đối tượng quyết định | Trạng thái và số gắn với đúng câu hỏi | Bằng chứng/người xác nhận |
|---|---|---|
| V1 — Posting Date tháng 11 | Đã nghiệm thu trên bản quan sát cũ: A = 80/B = 60/tổng 140; giữ nguyên định nghĩa và hồ sơ, không ghi đè | Giữ hợp đồng v1, thời điểm quan sát, tập khóa và kết quả được phép lưu; người chấp nhận báo cáo chịu trách nhiệm hồ sơ đã ký |
| V2 — Document Date tháng 11 | Ứng viên, chưa được chấp nhận: A = 65/B = 60/tổng 125 trên tập kiểm chứng tương ứng | Chủ chỉ tiêu xác nhận ngữ nghĩa/ngày và khóa gây chênh −15; người chấp nhận báo cáo duyệt mục đích và phạm vi trước khi dùng v2 thay một đầu ra nghiệp vụ |
| Yêu cầu ghi đè v1 | Không chấp nhận theo dữ kiện đề bài: chưa có phê duyệt thay đổi yêu cầu | Lưu lý do đề xuất, người đề xuất và quyết định; nếu được duyệt về sau thì lập phiên bản/biên bản mới có liên kết v1, không xóa dấu vết |
| Khả năng tái hiện dữ liệu cũ | Chưa thể xác nhận bằng chạy live vì hệ không có chức năng truy lại trạng thái cũ | Dùng bằng chứng lịch sử hợp lệ; không coi variant là snapshot và không tự đánh PASS cho ca không có nguồn/mẫu chứng minh |

V1 và v2 có thể cùng được giữ cho hai câu hỏi hợp lệ. Phê duyệt v2 không tự làm 140 thành sai hay biến 125 thành bằng chứng của Posting Date.

| Ca hồi quy | Đầu vào | Điều kiện đạt |
|---|---|---|
| Đúng câu hỏi v1 | v1 với Posting Date tháng 11 trên tập mẫu được duyệt | A = 80/B = 60/tổng 140 đúng phạm vi mẫu, bản v1 không bị sửa |
| Đúng câu hỏi v2 | v2 Document Date tháng 11 trên tập mẫu tương ứng | A = 65/B = 60/tổng 125, giải thích khóa gây chênh −15 |
| Mở lại bản sạch | Đóng/mở theo đường kiểm chứng rồi chọn từng bản | Trường ngày và khoảng hữu hiệu đúng từng hợp đồng, query mới hoàn tất |
| Quyền giới hạn | Người dùng thử chỉ được A theo phê duyệt | Không lộ B = 60/tổng đầy đủ; số A theo bản và mẫu được chọn |
| Dữ liệu thay đổi | Bản quan sát mới khác bản cũ đã giữ | Lập biên bản mới và giải thích thay đổi, không thay ảnh cũ mà không dấu vết |

Nếu không có nguồn/mẫu đủ để chứng minh 140 trong hệ hiện tại, ghi rõ ca tái hiện live chưa thể xác nhận và dùng bằng chứng lịch sử hợp lệ; không tự đánh PASS.

</details>

<details>
<summary>Đối chiếu câu hỏi tự kiểm tra</summary>

1. Tên chỉ là nhãn. Điều kiện có thể đang bị sửa, bị ngữ cảnh thay, ngày tương đối được giải khác; quyền và dữ liệu quan sát cũng có thể thay. Phải so phạm vi hữu hiệu, lần chạy và bằng chứng nguồn.
2. Ngày tương đối phù hợp quy trình tác nghiệp cuốn chiếu; ngày cố định phù hợp baseline một kỳ xác định. Khi ghi nhận kết quả tương đối, lưu quy tắc, mốc ngày tham chiếu và giá trị ngày/kỳ đã giải, cùng múi giờ nếu ảnh hưởng đến biên.
3. Không. Chia sẻ định nghĩa lựa chọn khác với quyền dữ liệu. Người nhận chỉ thấy phạm vi được cấp và phải có expected riêng theo tài khoản.
4. Không. Bảng còn hiển thị có thể thuộc lần trước. Lưu lỗi và trạng thái chưa có kết quả mới; chỉ chấp nhận số sau một lần thực thi đã xác minh.
5. Tên trường, mapping, query, loại trừ, quyền hoặc hành vi ngày có thể thay mà thao tác lưu vẫn thành công. Bộ mẫu có chứng từ biên, phân bổ theo công ty và ca quyền kiểm tra ý nghĩa nghiệp vụ mà Save không chứng minh.

</details>

## 11. Checklist nghiệm thu biến thể đối chiếu

- [ ] Đã định danh đúng ứng dụng, edition, release và loại variant được hỗ trợ.
- [ ] Mỗi điều kiện có trường/ngữ nghĩa, toán tử, giá trị và lớp thực thi rõ ràng.
- [ ] Trường ngày, chế độ cố định/tương đối, khoảng thực tế và kỳ tài chính nếu có đã được chốt.
- [ ] Công ty, ledger, tiền tệ, đơn vị, trạng thái và điều kiện loại trừ không bị bỏ ngỏ.
- [ ] Đã lưu mới/mở lại và xác minh trạng thái sạch theo đúng cơ chế ứng dụng.
- [ ] Đã thử đúng đường vào, gồm ca có ngữ cảnh điều hướng nếu dùng trong công việc.
- [ ] Đã xác nhận query mới thực thi thành công, không dùng nhầm bảng còn lại từ lần trước.
- [ ] Số khóa, số theo công ty và tổng khớp nguồn độc lập trong phạm vi người chạy được phép.
- [ ] Hồ sơ lần chạy ghi rõ bản quan sát dữ liệu; không coi variant là snapshot hoặc truy vấn lịch sử.
- [ ] Chia sẻ, mặc định và quyền sửa variant theo đúng thẩm quyền; không tự mở phạm vi toàn cục.
- [ ] Đã thử tài khoản có quyền giới hạn và tài khoản không có quyền, kể cả đường xuất dữ liệu phù hợp.
- [ ] Có quy tắc phiên bản, người xác nhận, bảo toàn bằng chứng cũ và tái kiểm sau thay đổi ứng dụng.

## 12. Ghi nhớ

Một biến thể đáng tin giúp **lặp lại lựa chọn**; một hồ sơ đối chiếu đáng tin còn giải thích **lần nào đã chạy, ai được thấy gì, nguồn lúc đó có gì và vì sao số khớp**. Giữ hai vai trò riêng biệt là cách tránh biến thao tác tiện dụng thành bằng chứng sai.

## 13. Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của SAP đã được kiểm tra theo tên và nội dung liên quan. Phải chọn phiên bản tài liệu khớp ứng dụng thực tế; bài không xác nhận tenant, edition hoặc quyền của người học đã có mọi chức năng được nhắc.

1. [SAP S/4HANA Cloud Public Edition — Filter Bar](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/bb3d42e09a664be49d88d485a12fa170.html): tra phạm vi filter bar và lưu thiết lập/bố cục thành view trong multidimensional data grid apps; không áp dụng máy móc cho mọi app.
2. [ABAP Platform — Managing Variants](https://help.sap.com/docs/ABAP_PLATFORM_NEW/468a97775123488ab3345a0c48cadd8f/8ce658e05498466d9a74823b94e840ac.html): phân biệt page/control variants và hành vi nạp lựa chọn khi có ngữ cảnh điều hướng trong SAP Fiori elements.
3. [SAP Fiori Elements — Configuring Default Filter Values](https://help.sap.com/docs/abap_platform/468a97775123488ab3345a0c48cadd8f/f27ad7bc1f9c4b0d947b1fb18c37e94c.html): kiểm tra tương tác giữa nguồn giá trị mặc định, user variant, SAP Fiori launchpad và navigation context ở đúng phiên bản.
4. [SAP — Dynamic Date Range Control in Analytical List Page](https://help.sap.com/docs/PRODUCTS/738e09d24ccb4fc59a4243a83572426c/07ac07806d3a487ca4a1958b31ee3ff6.html): tra khả năng lưu và tái dùng ngày tương đối của các analytical list page có hỗ trợ; không suy thành một khoảng cố định.
5. [SAP — Step 7: View Management](https://help.sap.com/docs/ABAP_PLATFORM_NEW/468a97775123488ab3345a0c48cadd8f/97fc0eaaf8b045779878ea829586da1a.html): tra ví dụ Smart Controls lưu thiết lập filter/bảng; tutorial không nối máy chủ persistence và chỉ giữ thay đổi trong phiên. Không dùng kết quả ví dụ để chứng minh biến thể của hệ thống thực đã được lưu lâu dài.
6. [SAP S/4HANA On-Premise — Working With Variants](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c6c3ffd90792427a9fee1a19df5b0925/c893e0535e56424de10000000a174cb4.html): tham chiếu khái niệm dùng lại tập điều kiện trong ngữ cảnh report HR cổ điển; không suy thao tác/thuộc tính đó áp dụng cho mọi báo cáo phân tích hoặc cơ chế view Fiori đang dùng.
