# Từ điển dữ liệu, quy tắc mã hóa và thuộc tính bắt buộc

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của từ điển dữ liệu (data dictionary) trong quản trị dữ liệu ERP và phân biệt nó với danh mục dữ liệu, glossary nghiệp vụ và danh mục mã tham chiếu.
2. Xác định các thuộc tính cần mô tả cho từng trường dữ liệu: định nghĩa, kiểu, định dạng, đơn vị, miền giá trị, nguồn, mức bắt buộc, quy tắc kiểm tra và người chịu trách nhiệm.
3. Thiết kế quy tắc mã hóa cho khách hàng, nhà cung cấp, hàng hóa, kho, đơn vị tính và các đối tượng chủ (master data) khác.
4. Phân biệt thuộc tính bắt buộc, bắt buộc có điều kiện, tùy chọn và do hệ thống sinh; tránh yêu cầu dữ liệu không cần thiết hoặc để thiếu dữ liệu làm hỏng quy trình.
5. Thiết lập vai trò data owner, data steward, người tạo, người duyệt và IT; tổ chức quy trình tạo mới, thay đổi, hợp nhất, khóa và lưu trữ dữ liệu.
6. Kiểm tra chất lượng, tính nhất quán và khả năng trao đổi dữ liệu giữa các phân hệ ERP và hệ thống tích hợp.

Bài thuộc chương **Quản trị dữ liệu** của module **ERP_IMPLEMENTATION**. Triển khai ERP đòi hỏi khảo sát và chuẩn hóa dữ liệu, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu và hỗ trợ vận hành. Nếu mỗi phòng ban hiểu một trường theo một cách, tự đặt mã riêng hoặc nhập thiếu thuộc tính cần thiết, hệ thống sẽ tạo ra trùng lặp, sai báo cáo, lỗi giao dịch và chi phí làm sạch kéo dài. Từ điển dữ liệu và quy tắc mã hóa tạo ra ngôn ngữ chung để con người, ERP và các hệ thống kết nối hiểu cùng một đối tượng.

## 1. Quản trị dữ liệu bắt đầu từ định nghĩa thống nhất

### 1.1. Từ điển dữ liệu là gì?

**Từ điển dữ liệu (data dictionary)** là tập hợp định nghĩa có kiểm soát về các đối tượng và trường dữ liệu mà hệ thống sử dụng. Nó trả lời những câu hỏi:

- Trường này có ý nghĩa nghiệp vụ gì?
- Được lưu dưới kiểu dữ liệu, độ dài và định dạng nào?
- Giá trị nào được phép và giá trị nào bị từ chối?
- Khi nào trường bắt buộc, khi nào có thể để trống?
- Ai sở hữu, ai được tạo/sửa/duyệt?
- Dữ liệu đến từ đâu, được dùng ở đâu và thay đổi thế nào?
- Nếu dữ liệu sai, ai xử lý và bằng chứng nào chứng minh đã sửa?

Từ điển dữ liệu không chỉ là danh sách tên cột trong cơ sở dữ liệu. Tên kỹ thuật payment_term chưa đủ để người dùng biết đây là điều khoản thanh toán của khách hàng, nhà cung cấp hay hợp đồng; tính theo ngày hóa đơn hay ngày nghiệm thu; ai được thay đổi và tác động đến hạn thanh toán ra sao.

### 1.2. Phân biệt các khái niệm liên quan

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Business glossary – thuật ngữ nghiệp vụ** | Tổ chức đang dùng từ này với nghĩa gì? | “Khách hàng đang hoạt động”, “đơn đã cam kết”, “tồn khả dụng”. |
| **Data dictionary – từ điển dữ liệu** | Trường/đối tượng được định nghĩa và kiểm tra ra sao? | customer_status: kiểu, mã hợp lệ, ý nghĩa, điều kiện chuyển trạng thái. |
| **Data catalog – danh mục tài sản dữ liệu** | Dữ liệu nằm ở đâu, ai quản lý, có thể tìm và sử dụng thế nào? | Bảng customer master, báo cáo AR, kho dữ liệu bán hàng. |
| **Reference data – dữ liệu tham chiếu** | Những mã chuẩn nào được dùng để phân loại? | Tiền tệ, quốc gia, đơn vị tính, nhóm thuế, phương thức thanh toán. |
| **Master data – dữ liệu chủ** | Đối tượng cốt lõi nào được nhiều quy trình cùng sử dụng? | Khách hàng, nhà cung cấp, hàng hóa, nhân viên, kho. |
| **Transaction data – dữ liệu giao dịch** | Sự kiện nghiệp vụ nào đã xảy ra? | Đơn mua, phiếu nhập, hóa đơn, phiếu thu, bút toán. |

Các khái niệm này liên kết với nhau. Ví dụ, glossary định nghĩa “khách hàng”; data dictionary định nghĩa từng trường của customer master; reference data cung cấp mã quốc gia và điều khoản thanh toán; catalog cho biết customer master được lưu ở hệ thống nào và ai quản lý.

### 1.3. Phân loại dữ liệu trong ERP

| Nhóm | Đặc điểm | Ví dụ | Cách quản trị |
|---|---|---|---|
| **Master data** | Tương đối ổn định, được nhiều giao dịch tham chiếu | Khách hàng, nhà cung cấp, hàng hóa, tài sản, nhân viên | Có owner, quy trình tạo/sửa/khóa và kiểm tra trùng |
| **Reference data** | Danh sách giá trị chuẩn dùng để phân loại/kiểm tra | Tiền tệ, quốc gia, tỉnh/thành, đơn vị tính, mã thuế | Quản lý phiên bản, nguồn chuẩn và ngày hiệu lực |
| **Transactional data** | Phát sinh theo sự kiện và thường có trạng thái | PO, SO, GR, GI, invoice, receipt, journal | Kiểm soát theo quy trình, không sửa tùy tiện sau ghi sổ |
| **Configuration data** | Tham số điều khiển hành vi hệ thống | Payment terms, approval limits, posting rules | Có change control, người duyệt và lịch sử |
| **Metadata** | Mô tả dữ liệu và cách dữ liệu được xử lý | Định nghĩa trường, mapping, lineage, schema | Quản lý tập trung và cập nhật theo phiên bản |

Phân loại đúng giúp tránh coi mọi bảng là master data. Ví dụ, điều khoản thanh toán là dữ liệu tham chiếu/cấu hình; từng lịch thanh toán của một hóa đơn là dữ liệu giao dịch.

## 2. Cấu trúc một mục từ điển dữ liệu

### 2.1. Những thuộc tính nên có

Một mục từ điển có thể gồm:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| Tên nghiệp vụ | Tên dễ hiểu với người dùng | Mã khách hàng |
| Tên kỹ thuật | Tên trường trong API/database | customer_id |
| Định nghĩa | Ý nghĩa chính xác và phạm vi | Mã duy nhất định danh một hồ sơ khách hàng trong ERP |
| Đối tượng/bảng | Nơi trường thuộc về | Customer master |
| Kiểu dữ liệu | Kiểu lưu trữ | String |
| Độ dài/độ chính xác | Giới hạn | 20 ký tự |
| Định dạng | Quy tắc trình bày/chuẩn | CUS- + 6 chữ số |
| Miền giá trị | Giá trị hợp lệ hoặc danh mục tham chiếu | Mã khách hàng đã được cấp |
| Đơn vị | Đơn vị đo nếu là số lượng/giá trị | kg, chiếc, VND |
| Mức bắt buộc | Luôn có, có điều kiện, tùy chọn, hệ thống sinh | Bắt buộc khi tạo hồ sơ bán hàng |
| Giá trị mặc định | Giá trị tự điền nếu có | Trạng thái DRAFT |
| Quy tắc kiểm tra | Điều kiện hợp lệ | Không trùng trong phạm vi pháp nhân |
| Nguồn chuẩn | Hệ thống hoặc hồ sơ có thẩm quyền | CRM hoặc ERP Customer Hub theo kiến trúc |
| Chủ sở hữu/steward | Ai quyết định và vận hành | Customer Data Owner / steward |
| Phân loại bảo mật | Mức nhạy cảm | Nội bộ, bí mật, dữ liệu cá nhân |
| Vòng đời | Tạo, sửa, ngừng sử dụng, lưu trữ | Không xóa vật lý nếu đã có giao dịch tham chiếu |
| Lineage/sử dụng | Nơi nhận và sử dụng dữ liệu | SO, invoice, AR, CRM, báo cáo |
| Phiên bản/hiệu lực | Khi nào định nghĩa có hiệu lực | v1.2, từ ngày 01/07/2026 |
| Ví dụ hợp lệ/không hợp lệ | Giúp người dùng và tester hiểu | CUS-000123 / CUS 123 |

Không phải mọi trường đều cần tất cả thuộc tính, nhưng các trường trọng yếu phải có đủ định nghĩa, owner, miền giá trị, mức bắt buộc, quy tắc kiểm tra và nguồn chuẩn.

### 2.2. Ví dụ một mục từ điển hoàn chỉnh

| Mục | Định nghĩa mẫu |
|---|---|
| Tên nghiệp vụ | Mã khách hàng |
| Tên kỹ thuật | customer_id |
| Đối tượng | Customer master |
| Định nghĩa | Mã định danh nội bộ ổn định của một hồ sơ khách hàng |
| Kiểu/độ dài | String, tối đa 20 ký tự |
| Định dạng | CUS- + 6 chữ số, ví dụ CUS-000123 |
| Bắt buộc | Bắt buộc; hệ thống sinh khi hồ sơ được tạo qua quy trình cấp mã |
| Duy nhất | Trong phạm vi tập đoàn theo quy tắc quản lý customer master |
| Có thể thay đổi? | Không sửa sau khi cấp; nếu sai xử lý bằng quy trình quản trị mã có kiểm soát |
| Nguồn chuẩn | Customer master hub được doanh nghiệp chỉ định |
| Owner | Customer Data Owner |
| Steward | Nhóm quản trị dữ liệu khách hàng |
| Bảo mật | Nội bộ; không chứa trực tiếp thông tin định danh cá nhân |
| Quy tắc tham chiếu | SO, invoice, AR, CRM và hệ thống tích hợp dùng cùng mã hoặc mapping đã duyệt |

Đây là quy tắc minh họa. Nếu doanh nghiệp dùng mã tự nhiên hoặc mã từ CRM, phải mô tả rõ nguồn cấp, phạm vi duy nhất và cách xử lý khi hệ thống nguồn thay đổi.

### 2.3. Định nghĩa phải tránh mơ hồ

Các định nghĩa sau chưa đủ:

- “Ngày tạo”: ngày nào, tạo ở hệ thống nào, theo múi giờ nào?
- “Giá trị đơn”: trước hay sau thuế, có gồm phí vận chuyển và chiết khấu không?
- “Khách hàng hoạt động”: có đơn trong 12 tháng, còn hợp đồng hay trạng thái master là Active?
- “Tồn kho”: tồn vật lý, tồn sẵn sàng bán, tồn khả dụng sau giữ chỗ hay tồn kế toán?

Một định nghĩa tốt cần xác định **đối tượng, phạm vi, sự kiện/mốc thời gian, đơn vị, cách tính và ngoại lệ**. Nếu hai phòng ban có hai cách hiểu, phải giải quyết ở business glossary và data owner trước khi cấu hình báo cáo.

## 3. Quy tắc mã hóa đối tượng dữ liệu

### 3.1. Mã định danh khác với thuộc tính mô tả

Mã định danh dùng để tham chiếu một đối tượng ổn định. Tên, địa chỉ, nhóm, khu vực hoặc trạng thái là thuộc tính mô tả có thể thay đổi. Không nên dùng một thuộc tính có thể thay đổi làm khóa duy nhất nếu không có lý do và cơ chế quản trị rõ.

Ví dụ:

- CUS-000123 là mã khách hàng nội bộ.
- Tên “Công ty An Phú” có thể đổi theo hồ sơ pháp lý.
- Địa chỉ giao hàng có thể có nhiều địa điểm.
- Nhóm khách hàng có thể thay đổi theo chính sách bán hàng.

Nếu mã khách được tạo từ tên công ty hoặc khu vực, mỗi lần đổi tên/chuyển địa điểm có thể buộc đổi mã và làm gãy tham chiếu ở SO, invoice, AR, hợp đồng và báo cáo.

### 3.2. Nguyên tắc thiết kế mã

1. **Duy nhất:** không trùng trong phạm vi đã xác định; nói rõ phạm vi là toàn tập đoàn, một pháp nhân hay một hệ thống.
2. **Ổn định:** không đổi khi tên, địa chỉ, nhóm hoặc người phụ trách thay đổi.
3. **Không tái sử dụng:** mã đã cấp không gán cho đối tượng khác, kể cả khi đối tượng cũ ngừng hoạt động.
4. **Có quy tắc rõ:** tiền tố, độ dài, ký tự cho phép, cách cấp và xử lý ngoại lệ được ghi trong từ điển.
5. **Không mã hóa quá nhiều ý nghĩa:** tránh nhúng các thuộc tính thường xuyên thay đổi vào mã.
6. **Có khả năng tích hợp:** thống nhất kiểu chuỗi, độ dài, chữ hoa/thường và xử lý số 0 đầu.
7. **Có thể mở rộng:** dự trù tăng số lượng, thêm pháp nhân, nhóm hàng hoặc khu vực.
8. **Có kiểm soát:** hệ thống cấp tự động hoặc steward được ủy quyền; không cho mỗi phòng ban tự phát minh mã.

### 3.3. Ví dụ quy tắc mã hóa

| Đối tượng | Mẫu mã minh họa | Quy tắc |
|---|---|---|
| Khách hàng | CUS-000123 | Prefix CUS- + số thứ tự 6 chữ số |
| Nhà cung cấp | SUP-000456 | Prefix SUP- + số thứ tự 6 chữ số |
| Hàng hóa | ITM-000789 | Prefix ITM- + số thứ tự 6 chữ số |
| Kho | WH-001 | Prefix WH- + số thứ tự 3 chữ số |
| Đơn vị tính | EA, BOX, KG | Dùng mã tham chiếu đã thống nhất, không tự tạo biến thể |
| Tiền tệ | VND, USD | Mã tiền tệ theo chuẩn được doanh nghiệp lựa chọn |
| Điều khoản thanh toán | NET30, PREPAID | Mã ngắn, định nghĩa riêng về mốc tính và hiệu lực |

Mẫu mã trên chỉ là ví dụ. Không suy ra cấu trúc mã thực tế của doanh nghiệp từ các ví dụ này; phải chọn prefix, độ dài và phạm vi duy nhất theo kiến trúc dữ liệu.

### 3.4. Vì sao không nên nhúng quá nhiều ý nghĩa?

Mã hàng HCM-ELEC-2026-0001 có thể được hiểu là hàng điện tử ở TP.HCM, tạo năm 2026. Nhưng mặt hàng có thể chuyển kho, đổi nhóm hoặc được dùng ở nhiều khu vực. Khi ý nghĩa đó thay đổi, mã trở nên sai hoặc cần đổi. Thay vào đó:

- Dùng mã ổn định ITM-000001.
- Lưu nhóm hàng, khu vực, ngày hiệu lực và thuộc tính phân loại ở các trường riêng.
- Dùng phân cấp danh mục hoặc taxonomy để báo cáo.

Mã có thể chứa một prefix phân biệt loại đối tượng để dễ đọc, nhưng tránh biến mã thành nơi lưu mọi thuộc tính nghiệp vụ.

### 3.5. Quy tắc định dạng và cấp mã

Một chính sách mã hóa nên quy định:

- Chữ hoa hay chữ thường; có chấp nhận Unicode không.
- Ký tự hợp lệ: chữ Latin, số, dấu gạch nối; có cấm dấu cách/ký tự đặc biệt không.
- Độ dài tối thiểu/tối đa và số chữ số.
- Có giữ số 0 ở đầu không; trường mã phải lưu dạng chuỗi, không chuyển thành số.
- Phạm vi duy nhất và cách chống trùng khi nhiều người tạo đồng thời.
- Ai được cấp mã thủ công; trường hợp nào hệ thống sinh.
- Cách xử lý mã đã cấp nhầm, mã trùng từ hệ thống nguồn và mã cũ khi hợp nhất.
- Quy tắc chuyển đổi/mapping giữa mã ERP cũ và mới.

**Không bỏ số 0 đầu:** 000123 và 123 có thể là hai mã khác nhau. Nếu lưu bằng kiểu số, hệ thống có thể làm mất số 0 và phá vỡ mapping. Mã định danh thường nên lưu dạng chuỗi theo định nghĩa dữ liệu.

### 3.6. Mã nội bộ, mã bên ngoài và mã tự nhiên

| Loại mã | Vai trò | Ví dụ |
|---|---|---|
| **Mã nội bộ (surrogate/business ID)** | Định danh ổn định trong ERP/tập đoàn | CUS-000123 |
| **Mã hệ thống ngoài** | Tham chiếu cùng đối tượng ở CRM, WMS hoặc nền tảng khác | CRM-92817 |
| **Mã tự nhiên** | Mã có ý nghĩa từ bên ngoài hoặc hồ sơ nghiệp vụ | Mã số thuế, GTIN, số đăng ký |

Không nên ép một mã ngoài làm mã nội bộ duy nhất nếu mã đó có thể thay đổi, trùng theo phạm vi hoặc không bao phủ mọi đối tượng. Dùng bảng cross-reference có nguồn, phạm vi, ngày hiệu lực và trạng thái để quản lý mapping.

## 4. Thuộc tính bắt buộc, có điều kiện và tùy chọn

### 4.1. Bốn mức cần phân biệt

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| **Bắt buộc (Required)** | Luôn cần có để tạo hoặc chuyển trạng thái theo quy trình | Mã đối tượng, tên pháp lý/tên hiển thị, trạng thái |
| **Bắt buộc có điều kiện (Conditional)** | Chỉ cần khi điều kiện nghiệp vụ xảy ra | Tài khoản ngân hàng khi chọn thanh toán chuyển khoản; số serial với hàng quản lý serial |
| **Tùy chọn (Optional)** | Có thể để trống mà không làm sai quy trình | Website khách hàng, ghi chú bổ sung |
| **Do hệ thống sinh (System-generated)** | Người dùng không nhập hoặc không được tự sửa | ID nội bộ, thời điểm tạo, người tạo, version |

Một trường có thể bắt buộc ở một bước nhưng không bắt buộc ở bước khác. Ví dụ, hồ sơ khách hàng ở trạng thái Lead có thể chưa cần hạn mức tín dụng; trước khi được phép tạo đơn bán chịu, hệ thống có thể yêu cầu nhóm tín dụng, điều khoản thanh toán và hạn mức được duyệt.

### 4.2. Không đồng nhất “bắt buộc trong form” với “bắt buộc trong mọi nghiệp vụ”

Một trường có thể:

- Bắt buộc khi tạo mới nhưng chỉ đọc sau khi hồ sơ được duyệt.
- Bắt buộc khi chọn một phương thức giao dịch cụ thể.
- Bắt buộc khi chuyển sang trạng thái Active/Released nhưng không cần ở trạng thái Draft.
- Được lấy tự động từ master data, không cần người dùng nhập lại.
- Không áp dụng cho một loại đối tượng hoặc một pháp nhân.

Do đó, từ điển dữ liệu nên ghi cả **mức bắt buộc** và **điều kiện kích hoạt**. Chỉ ghi Required = Yes thường chưa đủ để cấu hình chính xác.

### 4.3. Ma trận thuộc tính mẫu theo đối tượng

Các bảng dưới đây là khung gợi ý. Trường pháp lý, thuế và chứng từ phải được kế toán/pháp chế xác nhận theo loại đối tượng, giao dịch và quy định áp dụng; không coi mọi trường ví dụ là bắt buộc chung cho mọi doanh nghiệp.

#### Khách hàng (Customer)

| Thuộc tính | Mức | Điều kiện/ghi chú |
|---|---|---|
| Mã khách hàng | System-generated/Required | Sinh theo quy tắc cấp mã, duy nhất |
| Loại khách hàng | Required | Tổ chức, cá nhân, đại lý hoặc nhóm phù hợp |
| Tên hiển thị | Required | Dùng trong giao dịch và báo cáo |
| Tên pháp lý | Conditional | Bắt buộc theo loại khách và chứng từ cần phát hành |
| Mã số thuế/số định danh | Conditional | Theo loại chủ thể và nghiệp vụ áp dụng |
| Địa chỉ | Conditional/Required by process | Địa chỉ đăng ký, xuất hóa đơn hoặc giao hàng có thể là các mục đích khác nhau |
| Quốc gia | Required | Hỗ trợ phân loại và địa chỉ |
| Tiền tệ giao dịch | Required by sales process | Có thể lấy mặc định theo hợp đồng/pháp nhân |
| Điều khoản thanh toán | Required before credit sale | Không nhất thiết cần ở hồ sơ lead |
| Hạn mức tín dụng | Conditional | Cần khi bán chịu; có owner phê duyệt |
| Email/điện thoại liên hệ | Conditional | Theo kênh thông báo và chính sách dữ liệu |
| Trạng thái | System-generated/Required | Draft, Pending, Active, Blocked, Inactive theo workflow |

#### Nhà cung cấp (Supplier)

| Thuộc tính | Mức | Điều kiện/ghi chú |
|---|---|---|
| Mã nhà cung cấp | System-generated/Required | Duy nhất |
| Loại nhà cung cấp | Required | Hàng hóa, dịch vụ, vận tải, cá nhân/tổ chức |
| Tên hiển thị/tên pháp lý | Required/Conditional | Theo loại chủ thể và chứng từ |
| Mã số thuế/thông tin đăng ký | Conditional | Theo chủ thể và yêu cầu giao dịch |
| Địa chỉ | Conditional/Required by process | Địa chỉ đăng ký, nhận hàng hoặc gửi chứng từ |
| Tiền tệ mua hàng | Required before PO | Có thể mặc định theo hợp đồng |
| Điều khoản thanh toán | Required before AP/PO | Theo hợp đồng đã duyệt |
| Tài khoản ngân hàng | Conditional | Bắt buộc trước khi chuyển khoản; cần xác minh và kiểm soát thay đổi |
| Người liên hệ | Conditional | Theo nhu cầu trao đổi |
| Trạng thái/đánh giá | Required by workflow | Chờ duyệt, hoạt động, bị chặn, ngừng |

#### Hàng hóa/dịch vụ (Item/Service)

| Thuộc tính | Mức | Điều kiện/ghi chú |
|---|---|---|
| Mã hàng | System-generated/Required | Duy nhất, ổn định |
| Tên hàng tiếng Việt | Required | Tên dùng trên giao dịch/báo cáo theo yêu cầu |
| Loại đối tượng | Required | Hàng tồn kho, dịch vụ, tài sản, vật tư tiêu hao… |
| Đơn vị tính cơ sở | Required | Dùng cho tồn kho và quy đổi |
| Nhóm hàng | Required | Phục vụ phân loại, kế toán, báo cáo |
| Mã vạch/GTIN | Conditional | Khi quản lý hoặc tích hợp yêu cầu |
| Theo dõi lô/serial | Conditional | Theo tính chất hàng và quy trình |
| Trọng lượng/kích thước | Conditional | Khi vận tải, kho hoặc tính cước cần |
| Thuế/phân loại kế toán | Required by transaction | Theo hàng hóa, pháp nhân và ngày hiệu lực |
| Giá mua/giá bán | Conditional | Quản lý theo bảng giá/hợp đồng, không nhất thiết nằm trong master |
| Trạng thái | Required | Draft, Active, Blocked, Discontinued |

#### Kho/địa điểm (Warehouse/Location)

| Thuộc tính | Mức | Điều kiện/ghi chú |
|---|---|---|
| Mã kho | System-generated/Required | Duy nhất trong phạm vi đã xác định |
| Tên kho | Required | Dễ nhận biết |
| Pháp nhân sở hữu/vận hành | Required | Xác định ranh giới hạch toán và quyền |
| Địa chỉ | Required by operation | Phục vụ giao nhận và kiểm soát địa điểm |
| Loại kho | Required | Kho thường, kho hàng lỗi, kho ký gửi… |
| Quản lý vị trí | Conditional | Khi dùng bin/location |
| Quy tắc tồn âm | Required by configuration | Có/không theo chính sách |
| Trạng thái | Required | Active/Inactive/Blocked |

### 4.4. Xác định thuộc tính bắt buộc theo sự kiện

Ví dụ quy trình khách hàng:

| Trạng thái/sự kiện | Thuộc tính cần có |
|---|---|
| Tạo Lead | Mã hệ thống, tên hiển thị, nguồn lead, người phụ trách |
| Chuyển thành khách hàng tiềm năng đủ điều kiện | Loại khách, thông tin liên hệ cần thiết, quốc gia |
| Tạo đơn bán | Pháp nhân bán, khách hàng Active, địa điểm giao, tiền tệ, mặt hàng, đơn vị, số lượng, điều khoản theo chính sách |
| Bán chịu | Hạn mức, điều khoản tín dụng, trạng thái tín dụng được duyệt |
| Lập hóa đơn | Thông tin người bán/người mua và nội dung theo loại hóa đơn, giao dịch và quy định áp dụng |
| Thanh toán | Phương thức, tham chiếu ngân hàng; tài khoản nhận tiền được xác minh nếu cần |

Quy tắc cần đặt tại bước mà dữ liệu trở nên cần thiết. Bắt buộc tất cả thông tin ngay khi tạo Lead có thể làm giảm khả năng nhập dữ liệu ban đầu; để đến lúc phát hành hóa đơn mới kiểm tra tên pháp lý hoặc mã số thuế lại khiến lỗi xuất hiện quá muộn.

## 5. Chất lượng dữ liệu và quy tắc kiểm tra

### 5.1. Các chiều chất lượng

| Chiều chất lượng | Câu hỏi | Ví dụ kiểm tra |
|---|---|---|
| **Completeness – đầy đủ** | Có đủ trường cần thiết cho mục đích không? | Khách bán chịu có điều khoản thanh toán và hạn mức được duyệt |
| **Accuracy – chính xác** | Giá trị có đúng thực tế/nguồn chuẩn không? | Tên pháp lý và mã số thuế khớp hồ sơ xác minh |
| **Validity – hợp lệ** | Giá trị có đúng kiểu, định dạng và miền cho phép không? | Ngày hiệu lực đúng định dạng, tiền tệ nằm trong danh mục |
| **Uniqueness – duy nhất** | Có bản ghi trùng không? | Một mã số thuế/pháp nhân không tạo hai hồ sơ cùng phạm vi nếu chính sách yêu cầu hợp nhất |
| **Consistency – nhất quán** | Các hệ thống và phân hệ có cùng nghĩa/giá trị không? | Cùng mã khách trong SO, invoice và AR |
| **Timeliness – kịp thời** | Dữ liệu được cập nhật khi nào và có đủ mới không? | Tài khoản ngân hàng thay đổi được xác minh trước lần thanh toán kế tiếp |
| **Integrity – toàn vẹn** | Quan hệ và ràng buộc có được giữ không? | Invoice tham chiếu đúng customer và sales order |

Không có một điểm chất lượng tổng thể đủ để che giấu lỗi trọng yếu. Một hồ sơ khách có 99% trường đầy đủ nhưng sai mã số thuế hoặc sai tài khoản ngân hàng vẫn có thể gây hậu quả nghiêm trọng.

### 5.2. Các loại quy tắc kiểm tra

- **Kiểm tra kiểu/định dạng:** độ dài, chữ/số, ngày, email, mã tham chiếu.
- **Kiểm tra miền giá trị:** chỉ nhận mã trạng thái hoặc tiền tệ đã được duyệt.
- **Kiểm tra duy nhất:** không trùng mã trong phạm vi quy định.
- **Kiểm tra liên trường:** ngày kết thúc không trước ngày bắt đầu; quốc gia phù hợp định dạng mã bưu chính.
- **Kiểm tra liên đối tượng:** kho thuộc pháp nhân được phép; đơn vị bán có quy đổi tới đơn vị cơ sở.
- **Kiểm tra theo trạng thái:** không kích hoạt hồ sơ khi thiếu điều kiện cần cho giao dịch.
- **Kiểm tra theo thời gian:** mã tham chiếu hoặc điều khoản phải còn hiệu lực tại ngày nghiệp vụ.
- **Kiểm tra rủi ro:** thay đổi tài khoản ngân hàng cần xác minh độc lập; hạn mức tín dụng cần người duyệt.

### 5.3. Ví dụ quy tắc kiểm tra cụ thể

| Đối tượng/trường | Quy tắc | Phản hồi khi sai |
|---|---|---|
| customer_id | Duy nhất, do hệ thống cấp, không tái sử dụng | Chặn tạo trùng; chuyển steward kiểm tra |
| payment_term | Phải tồn tại trong reference data và còn hiệu lực | Không cho xác nhận đơn/PO |
| base_uom | Phải là đơn vị hợp lệ; quy đổi cần hệ số dương | Chặn kích hoạt item |
| valid_to | Không nhỏ hơn valid_from | Báo lỗi liên trường |
| bank_account | Thay đổi phải có bằng chứng và người duyệt độc lập | Giữ trạng thái chờ xác minh |
| warehouse_id | Thuộc pháp nhân và loại hàng được phép | Chặn giao dịch không hợp lệ |
| tax_code | Áp dụng đúng hàng hóa/giao dịch và ngày hiệu lực | Chuyển kế toán thuế xác minh |
| credit_limit | Giá trị và ngày hiệu lực được người có thẩm quyền duyệt | Không cho người tạo tự nâng hạn mức |

### 5.4. Chất lượng phải được kiểm tra ở nhiều điểm

Một trường bắt buộc không nên chỉ được kiểm tra trên giao diện:

1. **UI:** hướng dẫn người dùng và hiển thị lỗi sớm.
2. **API/backend:** kiểm tra lại để tích hợp không thể bỏ qua quy tắc.
3. **Import/migration:** kiểm tra file hàng loạt, mapping và dữ liệu cũ.
4. **Batch/job:** phát hiện lỗi sau đồng bộ hoặc xử lý theo lô.
5. **Báo cáo chất lượng:** theo dõi tỷ lệ thiếu, trùng, sai và quá hạn cập nhật.

Nếu UI chặn thiếu payment_term nhưng API cho phép tạo khách bán chịu mà không có trường này, quy tắc chưa được thực thi đầy đủ.

## 6. Ownership và stewardship

### 6.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| **Data Owner** | Chịu trách nhiệm nghiệp vụ cuối cùng cho miền dữ liệu; phê duyệt định nghĩa, quy tắc, quyền và ngoại lệ |
| **Data Steward** | Vận hành quy trình dữ liệu hằng ngày; kiểm tra chất lượng, xử lý trùng, hỗ trợ người tạo và cập nhật từ điển |
| **Data Creator** | Tạo dữ liệu theo hướng dẫn, cung cấp bằng chứng và chịu trách nhiệm tính đúng của thông tin đã nhập |
| **Approver** | Phê duyệt hồ sơ hoặc thay đổi theo thẩm quyền; có thể là owner hoặc người được ủy quyền |
| **IT/Data Engineer** | Quản lý mô hình kỹ thuật, validation, mapping, tích hợp, log và công cụ chất lượng |
| **Process Owner** | Xác định dữ liệu cần thiết tại từng bước quy trình và chấp nhận tác động nghiệp vụ |
| **Security/Privacy/Legal** | Xác định yêu cầu bảo vệ, phân loại và xử lý dữ liệu theo thẩm quyền |

Data Owner không nhất thiết là DBA hoặc người quản trị phần mềm. Người sở hữu dữ liệu là người có thẩm quyền quyết định ý nghĩa và cách sử dụng nghiệp vụ; IT bảo đảm hệ thống thực thi đúng quyết định.

### 6.2. Ví dụ phân công theo miền dữ liệu

| Miền | Data Owner gợi ý | Steward gợi ý |
|---|---|---|
| Khách hàng | Giám đốc kinh doanh/đầu mối quản trị khách hàng | Nhóm master data bán hàng |
| Nhà cung cấp | Giám đốc mua hàng/finance theo chính sách | Nhóm quản trị nhà cung cấp |
| Hàng hóa | Chủ sản phẩm/supply chain | Nhóm master data vật tư |
| Tài khoản kế toán | Kế toán trưởng | Nhóm kế toán tổng hợp |
| Nhân viên | HR owner | HR operations |
| Kho/địa điểm | Supply chain/operations | Quản lý kho |
| Tiền tệ/thuế | Finance/tax owner | Kế toán thuế/treasury |

Đây là gợi ý; tổ chức phải chỉ định owner cụ thể và người thay thế, không chỉ ghi tên phòng ban chung chung.

### 6.3. Tách nhiệm vụ và nhật ký

Với dữ liệu có ảnh hưởng tài chính hoặc thanh toán, nên tách người tạo và người duyệt. Ví dụ:

- Người tạo nhà cung cấp không tự phê duyệt thay đổi tài khoản ngân hàng.
- Người tạo bảng giá không tự phê duyệt mức giảm vượt quyền.
- Người nhập mã tài khoản kế toán không tự phê duyệt cấu hình hạch toán.
- Quản trị kỹ thuật không tự thay đổi dữ liệu nghiệp vụ để bỏ qua kiểm soát.

Audit trail cần ghi ai tạo/sửa/duyệt, trường nào thay đổi, giá trị cũ/mới, thời điểm, lý do, tài liệu tham chiếu và phiên bản quy tắc áp dụng.

## 7. Vòng đời dữ liệu chủ và reference data

### 7.1. Quy trình tạo mới

Một quy trình tạo master data điển hình:

1. Người dùng gửi yêu cầu và chọn đúng loại đối tượng.
2. Hệ thống kiểm tra trùng theo mã, tên, mã số thuế hoặc khóa tự nhiên phù hợp.
3. Người tạo điền thuộc tính bắt buộc theo loại đối tượng và mục đích sử dụng.
4. Steward rà soát định dạng, bằng chứng, phân loại và liên kết.
5. Owner/người duyệt phê duyệt các trường nhạy cảm hoặc trường có ảnh hưởng tài chính.
6. Hệ thống cấp mã, ghi lịch sử và kích hoạt theo trạng thái.
7. Dữ liệu được đồng bộ tới các phân hệ/hệ thống liên quan theo mapping đã duyệt.

Không nên cho mọi người dùng tạo ngay bản ghi Active nếu dữ liệu cần kiểm tra trước khi giao dịch.

### 7.2. Thay đổi và ngày hiệu lực

Khi đổi tên pháp lý, địa chỉ, nhóm hàng, điều khoản hoặc tài khoản ngân hàng:

- Xác định thay đổi là sửa thuộc tính hiện tại hay tạo phiên bản có ngày hiệu lực.
- Lưu giá trị cũ, mới, lý do, người yêu cầu và bằng chứng.
- Đánh giá ảnh hưởng đến giao dịch đang mở, hợp đồng, hóa đơn, công nợ và hệ thống tích hợp.
- Duyệt theo mức rủi ro; cập nhật ở nguồn chuẩn rồi đồng bộ.
- Kiểm tra giao dịch sau thay đổi và xử lý lỗi đồng bộ.

Không sửa dữ liệu chủ theo cách làm thay đổi ngược chứng từ lịch sử. Nếu cần lưu tên/địa chỉ tại thời điểm phát hành chứng từ, hệ thống phải lưu snapshot hoặc tham chiếu phiên bản phù hợp.

### 7.3. Hợp nhất, khóa và lưu trữ

Khi phát hiện hai hồ sơ cùng một khách hàng:

1. Xác minh đó thực sự là cùng một pháp nhân/chủ thể hay hai chi nhánh/đơn vị khác nhau.
2. Chọn hồ sơ chuẩn (survivor) theo quy tắc owner đã duyệt.
3. Lập mapping mã cũ → mã chuẩn; giữ lịch sử và nguồn.
4. Chuyển các tham chiếu được phép; không ghi đè hoặc xóa lịch sử giao dịch.
5. Khóa hồ sơ trùng, ngăn phát sinh mới và đồng bộ mapping tới hệ thống liên quan.
6. Đối soát SO, PO, invoice, AR/AP, tồn kho và báo cáo trước/sau.

**Khóa (block/inactivate) khác xóa (delete).** Một đối tượng đã được giao dịch tham chiếu thường cần được khóa hoặc lưu trữ theo chính sách, thay vì xóa vật lý làm mất dấu vết.

### 7.4. Quản lý reference data

Danh mục mã như tiền tệ, quốc gia, đơn vị tính, phương thức thanh toán và nhóm thuế cần có:

- Nguồn chuẩn và người quản lý.
- Mã, tên hiển thị, mô tả và ngôn ngữ.
- Ngày hiệu lực/hết hiệu lực.
- Quy tắc không sửa mã đã được giao dịch tham chiếu.
- Mapping với mã của hệ thống ngoài.
- Quy trình thêm mã mới, ngừng mã cũ và chuyển đổi.

Không tự tạo một mã mới chỉ vì hệ thống ngoài gửi giá trị lạ. Đưa giá trị vào hàng chờ mapping/exception để owner xác nhận.

## 8. Dữ liệu giữa các phân hệ và tích hợp

### 8.1. Chỉ định nguồn dữ liệu chuẩn

Trong ERP nhiều phân hệ hoặc nhiều hệ thống, một đối tượng có thể xuất hiện ở CRM, ERP, WMS, HRM, ngân hàng và nền tảng hóa đơn. Cần xác định **system of record** cho từng miền:

| Miền dữ liệu | Nguồn chuẩn minh họa | Hệ thống nhận |
|---|---|---|
| Khách hàng và điều khoản bán | Customer Hub/ERP theo kiến trúc đã duyệt | CRM, Sales, AR, BI |
| Hàng hóa và đơn vị tính | ERP Product Master | WMS, mua hàng, bán hàng, BI |
| Nhà cung cấp và thông tin thanh toán | ERP Supplier Master hoặc nền tảng vendor đã chỉ định | Procurement, AP, payment platform |
| Nhân viên và tổ chức | HRM/HR master | ERP, workflow, IAM |
| Kho và vị trí | ERP/WMS theo ranh giới sở hữu dữ liệu | Inventory, procurement, sales |
| Tài khoản kế toán | ERP Finance | Các phân hệ ghi sổ và báo cáo |

Ví dụ chỉ mang tính minh họa. Doanh nghiệp cần chỉ định một nguồn có thẩm quyền cho từng trường/miền; không phải mọi thuộc tính của một đối tượng đều nhất thiết có cùng nguồn.

### 8.2. Hợp đồng dữ liệu (data contract)

Mỗi giao diện nên mô tả:

- Tên đối tượng, mục đích và chủ sở hữu.
- Schema, kiểu, độ dài, trường bắt buộc/có điều kiện.
- Mã nội bộ và mã ngoài, quy tắc mapping.
- Quy tắc ngày hiệu lực, múi giờ, đơn vị và tiền tệ.
- Quy tắc tạo mới/cập nhật/ngừng hoạt động.
- Xử lý bản tin trùng, thứ tự bản tin, retry và idempotency.
- Mã lỗi, hàng chờ ngoại lệ, đối soát và SLA.
- Phân loại dữ liệu, xác thực, mã hóa và log.
- Phiên bản schema và quy trình thông báo thay đổi.

Không tự động bỏ qua trường không nhận diện hoặc giá trị ngoài miền. Bản tin cần được từ chối có lý do hoặc đưa vào hàng chờ xử lý; người sở hữu dữ liệu phải quyết định mapping.

### 8.3. Kiểm soát đồng bộ

Ví dụ một khách hàng được cập nhật địa chỉ:

1. Người dùng gửi yêu cầu thay đổi trong hệ thống nguồn chuẩn.
2. Steward xác minh và owner duyệt.
3. Hệ thống ghi version và effective date.
4. Event/API gửi mã khách, trường thay đổi, version và correlation ID.
5. CRM/ERP/WMS nhận bản tin, kiểm tra version và cập nhật theo mapping.
6. Hệ thống ghi ACK hoặc lỗi; lỗi được retry có kiểm soát hoặc đưa vào exception queue.
7. Báo cáo đối soát cho biết hệ thống nào đã cập nhật, hệ thống nào còn lệch.

Nếu một hệ thống đích từ chối dữ liệu, không nên lặp vô hạn hoặc ghi đè phiên bản mới bằng bản tin cũ. Cần xử lý thứ tự, version và trạng thái đồng bộ rõ ràng.

## 9. Di chuyển và làm sạch dữ liệu khi triển khai ERP

### 9.1. Trình tự quản trị dữ liệu migration

1. **Inventory:** liệt kê bảng, file, trường, chủ sở hữu và hệ thống nguồn.
2. **Profiling:** đo số lượng, null, trùng, sai định dạng, giá trị ngoài miền và quan hệ mồ côi.
3. **Mapping:** ánh xạ trường nguồn sang trường đích; xác định biến đổi và quy tắc chuyển mã.
4. **Cleansing:** xử lý trùng, chuẩn hóa, bổ sung hoặc loại dữ liệu theo quyết định owner.
5. **Trial load:** nạp thử và kiểm tra validation, khóa, quan hệ, số lượng và tổng giá trị.
6. **Reconciliation:** đối chiếu nguồn–đích theo số bản ghi, tổng tiền, số dư, số lượng và trạng thái.
7. **Sign-off:** owner xác nhận dữ liệu trong phạm vi đã đạt tiêu chí.
8. **Cutover load:** chạy tải cuối, ghi log và đối soát trước khi mở giao dịch.

### 9.2. Không tự suy đoán dữ liệu thiếu

Ví dụ file khách hàng cũ thiếu quốc gia, có hai địa chỉ khác nhau và mã khách trùng. Không nên tự lấy quốc gia từ số điện thoại hoặc chọn địa chỉ mới nhất mà không có quy tắc. Đưa các bản ghi vào exception list với:

- Mã nguồn và dòng dữ liệu.
- Trường mâu thuẫn/thiếu.
- Giá trị đề xuất và căn cứ.
- Owner/steward xử lý.
- Quyết định, ngày và bằng chứng.

Chỉ biến đổi hàng loạt khi có quy tắc đã được owner duyệt, có thể lặp lại và có thể đối soát.

### 9.3. Tiêu chí chất lượng trước khi chuyển đổi

Ví dụ tiêu chí dự án:

- 100% mã đối tượng trong phạm vi được duy nhất theo phạm vi quy định.
- 100% khóa tham chiếu trọng yếu hợp lệ.
- Không còn bản ghi thiếu thuộc tính bắt buộc cho giao dịch go-live.
- Sai lệch tổng giá trị/tồn kho/công nợ nằm trong ngưỡng được finance và owner phê duyệt.
- Tất cả ngoại lệ còn lại có owner, quyết định và cách xử lý sau cutover.
- Mapping giữa mã cũ và mã mới được lưu và kiểm tra.

Các ngưỡng là quyết định dự án theo rủi ro, không phải tỷ lệ chuẩn áp dụng cho mọi ERP. Với trường pháp lý, tài khoản ngân hàng hoặc kiểm soát tài chính, có thể yêu cầu không có sai lệch chưa xử lý.

## 10. Bộ kiểm thử từ điển dữ liệu và quy tắc mã hóa

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **DG-01** | Tạo khách hàng thiếu tên hiển thị | Chặn ở bước yêu cầu tên |
| **DG-02** | Tạo mã khách hàng đã tồn tại | Chặn trùng và đề nghị kiểm tra hồ sơ hiện hữu |
| **DG-03** | Nhập mã có khoảng trắng/ký tự cấm | Chuẩn hóa hoặc từ chối theo chính sách |
| **DG-04** | Mã có số 0 đầu được import | Giữ nguyên dạng chuỗi và mapping |
| **DG-05** | Hai người đồng thời yêu cầu cấp mã | Không cấp trùng; có cơ chế sequence/transaction |
| **DG-06** | Khách ở trạng thái Lead tạo đơn bán chịu | Chặn hoặc yêu cầu chuyển trạng thái và bổ sung điều kiện tín dụng |
| **DG-07** | Nhà cung cấp đổi tài khoản ngân hàng | Chờ xác minh và phê duyệt độc lập |
| **DG-08** | Item quản lý serial nhưng thiếu serial ở giao dịch cần theo dõi | Chặn giao dịch hoặc yêu cầu serial |
| **DG-09** | Dịch vụ không có đơn vị tính hàng hóa | Cho phép theo rule dịch vụ đã duyệt |
| **DG-10** | Mã tiền tệ không nằm trong reference data | Từ chối hoặc đưa vào exception mapping |
| **DG-11** | Ngày hết hiệu lực trước ngày bắt đầu | Chặn do vi phạm liên trường |
| **DG-12** | Mã đã ngừng sử dụng được tham chiếu bởi chứng từ cũ | Cho phép đọc lịch sử; không cho giao dịch mới nếu policy cấm |
| **DG-13** | Hợp nhất hai hồ sơ khách hàng | Giữ mapping, lịch sử và tham chiếu giao dịch |
| **DG-14** | API gửi bản tin cũ sau bản tin mới | Không ghi đè version mới hơn |
| **DG-15** | Import hàng loạt có trường bắt buộc thiếu | Báo lỗi theo dòng, không âm thầm bỏ giá trị |
| **DG-16** | Thay đổi định nghĩa trường có ảnh hưởng báo cáo | Có version, impact assessment và phê duyệt |

Mỗi test cần lưu môi trường, phiên bản từ điển, input, người thực hiện, expected/actual result và bằng chứng. Với test mã hóa, phải kiểm tra cả UI, API, import, migration và tích hợp.

## 11. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Từ điển chỉ liệt kê tên cột | Người dùng vẫn hiểu khác nhau về ý nghĩa và cách tính | Thêm định nghĩa, owner, miền giá trị, mức bắt buộc và quy tắc |
| Mỗi phòng ban tự đặt mã | Trùng lặp, khó tích hợp và báo cáo | Có chuẩn mã tập trung, cấp mã và stewardship |
| Nhúng khu vực/nhóm/trạng thái vào mã | Mã sai khi thuộc tính thay đổi | Dùng ID ổn định, giữ phân loại ở trường riêng |
| Lưu mã có số 0 đầu dưới dạng số | Mất ký tự và sai mapping | Lưu mã định danh dạng chuỗi |
| Bắt buộc mọi trường ngay từ đầu | Người dùng nhập giả hoặc không tạo được hồ sơ sớm | Gắn required theo trạng thái và mục đích |
| Chỉ kiểm tra ở UI | API/import có thể đưa dữ liệu sai vào | Validation tại backend, import và batch |
| Không có owner | Không ai quyết định ngoại lệ hoặc sửa định nghĩa | Chỉ định owner và steward theo miền |
| Xóa hồ sơ trùng sau khi hợp nhất | Mất liên kết và dấu vết lịch sử | Survivor record, cross-reference và khóa hồ sơ cũ |
| Đồng bộ không có version | Bản tin cũ ghi đè dữ liệu mới | Version, sequence, idempotency và đối soát |
| Migration tự suy đoán dữ liệu thiếu | Dữ liệu sai được nhân rộng sang mọi phân hệ | Exception list và phê duyệt theo owner |

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Hoàn thiện từ điển dữ liệu

Nhóm dự án có trường credit_limit trong customer master. Người dùng chỉ ghi mô tả “Hạn mức khách hàng”, kiểu dữ liệu decimal, không có owner hoặc điều kiện bắt buộc.

**Yêu cầu:** Nêu tối thiểu sáu thông tin cần bổ sung để trường có thể cấu hình và kiểm thử.

**Tự đối chiếu:** Cần xác định định nghĩa và đơn vị tiền tệ; độ chính xác/làm tròn; phạm vi pháp nhân/tiền tệ; trường hợp áp dụng (bán chịu, loại khách); giá trị mặc định và miền hợp lệ; ngày hiệu lực; owner/steward; nguồn phê duyệt; ai được xem/sửa/duyệt; cách tính exposure và quy tắc hold; lineage tới SO/AR/report.

### Bài 2 — Thiết kế mã ổn định

Doanh nghiệp đang dùng mã khách HCM-DL-2026-001, trong đó HCM là khu vực, DL là nhóm đại lý và 2026 là năm tạo. Khách hàng chuyển sang nhóm bán trực tiếp và mở thêm địa điểm ở tỉnh khác.

**Yêu cầu:** Nêu vấn đề và đề xuất cách quản lý mã.

**Tự đối chiếu:** Mã đang nhúng các thuộc tính có thể thay đổi. Nên dùng ID ổn định như CUS-000123; lưu nhóm khách, khu vực, ngày tạo và địa điểm thành thuộc tính riêng có hiệu lực. Nếu cần giữ mã cũ, lưu alias/cross-reference, không đổi ID đã được giao dịch tham chiếu.

### Bài 3 — Thuộc tính bắt buộc có điều kiện

Một nhà cung cấp chỉ nhận thanh toán chuyển khoản. Hồ sơ hiện có tên, mã nội bộ và địa chỉ nhưng chưa có tài khoản ngân hàng. Nhân viên muốn kích hoạt nhà cung cấp để tạo PO ngay.

**Yêu cầu:** Tài khoản ngân hàng nên là bắt buộc ở bước nào? Cần kiểm soát gì?

**Tự đối chiếu:** Có thể cho phép tạo hồ sơ/PO ở trạng thái phù hợp nếu quy trình mua hàng cho phép, nhưng phải yêu cầu tài khoản đã xác minh trước khi lập lệnh thanh toán. Thay đổi tài khoản cần bằng chứng, xác minh độc lập, người duyệt và audit; không cho người tạo tự duyệt.

### Bài 4 — Xử lý trùng khách hàng

CRM gửi khách CRM-1001, ERP đã có CUS-000123 với cùng mã số thuế và tên gần giống. Một khách hàng khác cùng tập đoàn có tên tương tự nhưng mã số thuế khác.

**Yêu cầu:** Có nên tự động hợp nhất hai hồ sơ chỉ dựa trên tên không?

**Tự đối chiếu:** Không. Dùng nhiều thuộc tính xác minh và phạm vi pháp nhân/chủ thể; tên gần giống không đủ. Steward kiểm tra, owner quyết định survivor, mapping CRM–ERP và cách xử lý giao dịch đã phát sinh. Hồ sơ có mã số thuế khác có thể là chủ thể khác và không được gộp chỉ vì cùng thương hiệu.

### Bài 5 — Kiểm soát bản tin tích hợp cũ

ERP đã nhận phiên bản 5 của địa chỉ khách hàng. Một bản tin đến muộn từ CRM mang phiên bản 4 và địa chỉ cũ.

**Yêu cầu:** Hệ thống đích nên xử lý thế nào?

**Tự đối chiếu:** So version/sequence và từ chối bản tin cũ hoặc đưa vào log; không ghi đè phiên bản 5. Ghi correlation ID, nguồn, thời điểm, mã lỗi và trạng thái đồng bộ để đối soát. Nếu version không rõ, đưa vào exception queue cho data steward/owner quyết định.

## Ghi nhớ

Quản trị dữ liệu ERP cần một **ngôn ngữ dữ liệu thống nhất**: mỗi đối tượng và trường có định nghĩa, kiểu, miền giá trị, mức bắt buộc, nguồn chuẩn, owner và vòng đời. Mã định danh nên duy nhất, ổn định, không tái sử dụng và không nhúng quá nhiều thuộc tính có thể thay đổi. Thuộc tính bắt buộc phải gắn với loại đối tượng, trạng thái và sự kiện nghiệp vụ; kiểm tra phải chạy ở UI, API, import và batch. Data owner quyết định ý nghĩa và ngoại lệ, steward quản lý chất lượng hằng ngày, IT thực thi quy tắc và lineage. Khi migration hoặc tích hợp, phải có mapping, version, đối soát và quy trình xử lý ngoại lệ. **Dữ liệu đúng ngay từ nguồn giúp quy trình ERP chạy đúng ở mọi phân hệ.**
