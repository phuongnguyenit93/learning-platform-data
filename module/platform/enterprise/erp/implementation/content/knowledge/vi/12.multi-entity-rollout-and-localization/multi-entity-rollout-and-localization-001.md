# Chọn quy trình và dữ liệu dùng chung cho mẫu triển khai toàn tập đoàn

> **Chương:** Triển khai nhiều đơn vị và bản địa hóa  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định quy trình, nguyên tắc kiểm soát và định nghĩa dữ liệu nên được chuẩn hóa ở cấp tập đoàn khi triển khai ERP cho nhiều pháp nhân, chi nhánh, nhà máy hoặc quốc gia.
2. Phân biệt global template, yêu cầu bản địa hóa bắt buộc và khác biệt vận hành hợp lệ của từng đơn vị.
3. Thiết kế mô hình dữ liệu dùng chung, dữ liệu riêng theo pháp nhân và cơ chế quản trị dữ liệu chủ (Master Data Management — MDM).
4. Đánh giá fit-gap để quyết định chuẩn hóa, cấu hình tham số, mở rộng, tích hợp hoặc chấp nhận ngoại lệ có kiểm soát.
5. Thiết lập governance, quyền quyết định, quản lý thay đổi và lộ trình rollout theo đợt để tái sử dụng mẫu mà vẫn đáp ứng yêu cầu địa phương.

## 2. Global template là gì và vì sao cần chọn đúng phạm vi?

Khi tập đoàn triển khai ERP ở nhiều công ty con, chi nhánh, nhà máy hoặc quốc gia, mỗi đơn vị thường có hệ thống cũ, cách đặt mã, quy trình phê duyệt, biểu mẫu và yêu cầu báo cáo riêng. Nếu triển khai từng đơn vị như dự án độc lập, tập đoàn dễ có nhiều phiên bản quy trình, dữ liệu trùng lặp, tích hợp phức tạp và chi phí vận hành cao. Nếu ép mọi đơn vị dùng một cách làm mà không xem xét luật và nghiệp vụ địa phương, hệ thống có thể không tuân thủ hoặc không vận hành được.

**Global template (mẫu triển khai toàn tập đoàn)** là bộ thiết kế chuẩn được quản trị tập trung và có thể tái sử dụng cho các đơn vị trong phạm vi. Nó không chỉ là cấu hình ERP. Một mẫu đủ rõ thường bao gồm:

- Quy trình đầu cuối, vai trò, điểm bàn giao và ngoại lệ chuẩn.
- Chính sách kiểm soát, hạn mức, phân tách nhiệm vụ (SoD) và nguyên tắc phê duyệt.
- Định nghĩa dữ liệu, mã dùng chung, cấu trúc tổ chức và quy tắc sở hữu dữ liệu.
- Cấu hình ERP, báo cáo, biểu mẫu, giao diện và nguyên tắc tích hợp.
- Quy tắc bảo mật, phân quyền, nhật ký, lưu giữ và quản trị thay đổi.
- Hướng dẫn vận hành, đào tạo, kiểm thử, cutover và tiêu chí nghiệm thu.

Mẫu tốt tạo ra **một lõi thống nhất có khả năng mở rộng**, đồng thời quy định cách xử lý khác biệt địa phương. Phạm vi dùng chung phải được quyết định dựa trên giá trị quản trị và vận hành, không chỉ dựa trên mong muốn có cấu hình giống nhau.

### 2.1. Ba lớp thiết kế cần tách

| Lớp | Nội dung | Ví dụ |
|---|---|---|
| **Global core — lõi toàn tập đoàn** | Quy tắc, dữ liệu và kiểm soát áp dụng chung | Duyệt PO theo hạn mức; định nghĩa nhà cung cấp; đối soát ba bên |
| **Local layer — lớp địa phương** | Tham số, trường dữ liệu, biểu mẫu, quy tắc pháp lý hoặc quy trình khác theo nơi hoạt động | Mã thuế, hóa đơn điện tử, định dạng thanh toán ngân hàng, ngôn ngữ chứng từ |
| **Entity/operating variation — biến thể đơn vị** | Khác biệt do mô hình kinh doanh, loại hình hoạt động hoặc mức trưởng thành | Nhà máy quản lý lô; công ty phân phối có nhiều lần giao hàng |

Không phải mọi khác biệt đều cần một nhánh quy trình riêng. Một số khác biệt chỉ là tham số cấu hình; một số thay đổi do luật; một số có thể được chuẩn hóa bằng cách cải tiến cách làm cũ. Phân loại đúng giúp tránh phát triển tùy biến quá mức.

## 3. Chọn quy trình nào làm chuẩn toàn tập đoàn?

### 3.1. Ưu tiên quy trình xuyên đơn vị

| Quy trình | Nội dung có thể chuẩn hóa | Khác biệt cần xem xét |
|---|---|---|
| **Procure-to-Pay (P2P)** | Đề nghị mua, duyệt, PO, đối chiếu PO–nhận hàng–hóa đơn, kiểm soát nhà cung cấp | Thuế, hóa đơn, phương thức thanh toán, mua dịch vụ, mua khẩn cấp |
| **Order-to-Cash (O2C)** | Đơn bán, kiểm tra tín dụng, giao hàng, lập hóa đơn, thu tiền | Thuế bán hàng, kênh phân phối, điều kiện giao hàng, hóa đơn địa phương |
| **Record-to-Report (R2R)** | Sổ cái, lịch khóa kỳ, đối soát, bút toán, báo cáo tập đoàn | Hệ thống tài khoản pháp định, lịch năm tài chính, chuẩn báo cáo |
| **Inventory/Warehouse** | Định nghĩa hàng, đơn vị tính, trạng thái tồn, kiểm kê, điều chuyển | Lô/serial, vị trí kho, hàng đặc thù, kho thuê ngoài |
| **Fixed Assets** | Vòng đời tài sản, mã tài sản, phân loại, phê duyệt tăng/giảm | Chính sách khấu hao, thuế, sổ kế toán địa phương |
| **Intercompany** | Định nghĩa đối tác nội bộ, đối chiếu, xác nhận số dư, quy tắc giao dịch | Giá chuyển nhượng, tiền tệ, thuế, điều kiện thanh toán và luật áp dụng |
| **Quản trị dữ liệu chủ** | ID toàn cục, quy tắc tạo/sửa, phê duyệt và chất lượng dữ liệu | Trường pháp lý, ngôn ngữ, mã địa phương và nguồn đăng ký |

Nên bắt đầu từ những luồng có giao dịch xuyên đơn vị, ảnh hưởng kiểm soát hoặc báo cáo tập đoàn. Một quy trình chỉ phát sinh ở một công ty con vẫn có thể cần theo chuẩn dữ liệu và kiểm soát chung, nhưng không nhất thiết ép mọi đơn vị sử dụng cùng chức năng.

### 3.2. Tiêu chí chọn phạm vi chuẩn hóa

Đánh giá từng quy trình theo các câu hỏi:

1. **Tương đồng nghiệp vụ:** Các đơn vị có cùng mục tiêu, bước chính và kết quả đầu ra không?
2. **Giá trị quản trị:** Chuẩn hóa có giúp tập đoàn nhìn được chi phí, tồn kho, công nợ, hiệu quả hoặc rủi ro theo cùng định nghĩa không?
3. **Yêu cầu pháp lý:** Có quy tắc địa phương bắt buộc khác nhau không? Khác biệt nằm ở dữ liệu, biểu mẫu hay toàn bộ quy trình?
4. **Mức trưởng thành:** Đơn vị có đủ dữ liệu, con người và hạ tầng để áp dụng mẫu không?
5. **Khả năng sản phẩm:** ERP hỗ trợ bằng cấu hình chuẩn, tham số hay cần tùy biến/tích hợp?
6. **Tác động chuyển đổi:** Có thay đổi lớn về trách nhiệm, phân quyền, thiết bị hoặc hệ thống cũ không?
7. **Tổng chi phí sở hữu:** Chi phí duy trì nhiều biến thể có lớn hơn chi phí chuẩn hóa và thay đổi cách làm không?
8. **Khả năng rollout:** Quy trình có thể thử ở đơn vị đại diện rồi tái sử dụng cho các đơn vị khác không?

Không nên quyết định dùng chung chỉ vì quy trình có tên giống nhau. Ví dụ, mua hàng tại văn phòng có thể là mua dịch vụ không qua kho, trong khi mua hàng tại nhà máy có nhận nguyên vật liệu theo lô, kiểm tra chất lượng và giao nhiều đợt. Có thể dùng chung nguyên tắc tạo yêu cầu, duyệt và kiểm soát nhà cung cấp, nhưng vẫn cần biến thể nhận hàng và kiểm tra chất lượng.

### 3.3. Phân loại quyết định quy trình

| Phân loại | Khi nào áp dụng | Quyết định thiết kế |
|---|---|---|
| **Global mandatory** | Kiểm soát, dữ liệu hoặc quy trình tập đoàn bắt buộc thống nhất | Không tự ý thay đổi tại địa phương; thay đổi qua design authority |
| **Global standard with local parameters** | Luồng chung nhưng giá trị/biểu mẫu khác theo địa phương | Dùng cùng cấu trúc, cấu hình tham số theo pháp nhân/quốc gia |
| **Approved local extension** | Có khác biệt hợp lệ và lợi ích rõ, không phá lõi chung | Mở rộng có tài liệu, owner, kiểm thử và kế hoạch bảo trì |
| **Temporary workaround** | Chưa kịp đáp ứng ở đợt đầu nhưng có biện pháp kiểm soát tạm | Có thời hạn, owner, đối soát và kế hoạch loại bỏ |
| **Out of scope/deferred** | Chưa thuộc đợt hoặc chưa đủ điều kiện | Ghi rõ phạm vi, hệ thống tạm và thời điểm xem xét |

Không chấp nhận ngoại lệ làm vi phạm luật, phá vỡ kiểm soát trọng yếu, gây mất khả năng đối soát hoặc khiến tập đoàn thiếu dữ liệu cần thiết cho nghĩa vụ báo cáo.

## 4. Chọn dữ liệu nào dùng chung?

Quy trình chuẩn chỉ vận hành được khi các đơn vị hiểu và sử dụng dữ liệu theo cùng định nghĩa. Nếu một đơn vị dùng mã EA là “cái”, đơn vị khác dùng EA là “hộp”, báo cáo tồn tập đoàn có thể cộng sai dù mọi chứng từ đã ghi nhận thành công.

### 4.1. Phân loại dữ liệu toàn cục và dữ liệu địa phương

| Nhóm dữ liệu | Thành phần thường dùng chung | Thuộc tính địa phương cần quản lý |
|---|---|---|
| **Tổ chức** | Global entity ID, quan hệ tập đoàn, mã đơn vị, phân cấp báo cáo | Mã đăng ký pháp nhân, địa chỉ, cơ quan quản lý, ngày hiệu lực |
| **Khách hàng** | Global party ID, nhóm khách hàng, quan hệ tập đoàn | Mã số thuế, địa chỉ hóa đơn, ngôn ngữ, điều kiện thuế địa phương |
| **Nhà cung cấp** | Global supplier ID, phân loại, trạng thái, quy tắc đánh giá | Mã đăng ký, thông tin ngân hàng, hồ sơ bắt buộc theo quốc gia |
| **Sản phẩm/hàng hóa** | Global item ID, mô tả chuẩn, nhóm hàng, thuộc tính cốt lõi | Mã hàng địa phương, nhãn, quy định xuất nhập, mô tả ngôn ngữ |
| **Đơn vị tính** | Bộ đơn vị chuẩn, quy tắc quy đổi và độ chính xác | Đơn vị bán/mua đặc thù nếu có căn cứ |
| **Tài khoản kế toán** | Group chart of accounts, nhóm báo cáo và mapping | Local statutory chart, tài khoản pháp định và quy tắc hạch toán |
| **Thuế** | Tax concept và taxonomy dùng để báo cáo tập đoàn | Mã thuế, thuế suất, điều kiện áp dụng, biểu mẫu theo luật |
| **Tiền tệ/tỷ giá** | Currency code, nguồn và thời điểm tỷ giá, quy tắc chuyển đổi tập đoàn | Đồng tiền chức năng/kế toán, tiền tệ giao dịch và báo cáo |
| **Kho/vị trí** | Mã kho toàn cục hoặc quy tắc đặt mã, loại kho, trạng thái | Địa chỉ, khu vực, quy tắc lưu trữ, điều kiện vận hành |
| **Nhân viên/người dùng** | Global person ID, quan hệ đơn vị, role catalog | Mã nhân viên địa phương, ngôn ngữ, dữ liệu nhân sự theo quy định |
| **Điều khoản thanh toán** | Định nghĩa số ngày, điều kiện chuẩn, mã phân loại | Ngày nghỉ, lịch ngân hàng, quy định hoặc điều kiện hợp đồng |

“Dùng chung” không có nghĩa mọi trường dữ liệu phải giống nhau. Cần thống nhất **định nghĩa, ID, kiểu dữ liệu, quy tắc chất lượng và cách quản lý**, sau đó cho phép thuộc tính địa phương theo quyền và mục đích.

### 4.2. Thiết kế mã toàn cục và mã địa phương

Một mô hình tham khảo:

~~~text
Global Item
  global_item_id: G-000123
  global_description: Industrial Bearing 6205
  base_uom: EA
  product_family: MECHANICAL_COMPONENT
  status: ACTIVE
       |
       +-- Local Item / Entity VN01
       |     local_item_code: VN-BRG-6205
       |     local_description: Vòng bi 6205
       |     local_tax_category: mã theo cấu hình được duyệt
       |
       +-- Local Item / Entity TH01
             local_item_code: TH-6205-BRG
             local_description: Bearing 6205
             local_tax_category: mã theo cấu hình được duyệt
~~~

Mô hình giữ một **định danh toàn cục ổn định**, đồng thời cho phép mỗi đơn vị có mã vận hành riêng. Cần có bảng cross-reference, ngày hiệu lực, trạng thái, nguồn tạo và người phê duyệt. Không tái sử dụng một mã toàn cục cho hai mặt hàng có đặc tính, đơn vị tính hoặc quy cách khác nhau chỉ vì tên gần giống.

### 4.3. Quy tắc chất lượng dữ liệu

Mỗi đối tượng dùng chung cần tiêu chí:

- **Uniqueness:** quy tắc xác định bản ghi trùng và quy trình hợp nhất.
- **Completeness:** trường bắt buộc theo global core và điều kiện địa phương.
- **Validity:** kiểu dữ liệu, miền giá trị, mã quốc gia, đơn vị tính và ngày hiệu lực.
- **Consistency:** cùng định nghĩa giữa ERP, kho, CRM, ngân hàng và báo cáo.
- **Timeliness:** thời hạn tạo/cập nhật và cách xử lý thay đổi có hiệu lực trong tương lai.
- **Traceability:** nguồn, người tạo/sửa, phê duyệt, lý do và lịch sử.

Không đặt quy tắc “một nhà cung cấp chỉ có một bản ghi trong toàn tập đoàn” nếu tập đoàn có nhiều pháp nhân ký hợp đồng hoặc thông tin pháp lý khác nhau. Có thể dùng **global party ID** để nhận diện cùng một đối tác, nhưng vẫn cần local supplier record theo pháp nhân mua hàng và điều kiện thanh toán/thuế tương ứng.

## 5. Quản trị dữ liệu chủ (MDM) và quyền sở hữu

### 5.1. Ai sở hữu dữ liệu nào?

| Đối tượng | Global data owner | Local data steward | Ví dụ quyết định |
|---|---|---|---|
| Chart of Accounts | Group Controller | Kế toán trưởng pháp nhân | Mapping tài khoản local vào group account |
| Item/Product | Group Supply Chain | Quản lý dữ liệu hàng tại đơn vị | Định nghĩa UoM, nhóm hàng và mã địa phương |
| Supplier | Group Procurement/Risk | Mua hàng hoặc AP địa phương | Tạo global party, bổ sung mã thuế/ngân hàng |
| Customer | Group Commercial/Finance | Sales Admin địa phương | ID toàn cục, điều khoản tín dụng, địa chỉ hóa đơn |
| Tax code | Group Tax policy | Tax/Finance địa phương | Tax concept chung và mã khai báo địa phương |
| Organization | Group Finance/HR | HR/Finance pháp nhân | Cấu trúc pháp lý, đơn vị báo cáo, ngày hiệu lực |
| User/Role | Group Security/IT | Local IT manager | Cấp quyền theo role và data scope được duyệt |

**Data owner** chịu trách nhiệm định nghĩa, chất lượng và chính sách; **data steward** xử lý yêu cầu hằng ngày theo quy tắc; IT quản trị nền tảng, luồng dữ liệu và công cụ. Không giao toàn bộ trách nhiệm dữ liệu cho IT nếu quyết định thuộc nghiệp vụ hoặc pháp lý.

### 5.2. Quy trình tạo/sửa dữ liệu

~~~mermaid
flowchart TD
    A[Đơn vị gửi yêu cầu tạo hoặc sửa dữ liệu] --> B[Kiểm tra trường bắt buộc và trùng lặp]
    B --> C{Dữ liệu hợp lệ?}
    C -->|Không| D[Trả yêu cầu bổ sung hoặc xử lý trùng]
    D --> A
    C -->|Có| E[Data steward xác nhận thuộc tính địa phương]
    E --> F{Thay đổi ảnh hưởng global core?}
    F -->|Có| G[Global data owner/design authority duyệt]
    F -->|Không| H[Local owner duyệt theo chính sách]
    G --> I[Ghi nhận thay đổi và đồng bộ hệ thống liên quan]
    H --> I
    I --> J[Kiểm tra chất lượng và lưu audit trail]
~~~

Quy trình thực tế có thể khác theo loại dữ liệu. Thay đổi tài khoản ngân hàng nhà cung cấp, mã số thuế hoặc tài khoản kế toán cần kiểm soát mạnh hơn việc sửa mô tả hiển thị. **Không để người tạo dữ liệu nhạy cảm tự duyệt thay đổi của mình** nếu chính sách yêu cầu độc lập.

### 5.3. Nguyên tắc nguồn dữ liệu chuẩn (system of record)

Với mỗi trường dữ liệu cần chỉ rõ:

- Hệ thống nào là nguồn chuẩn: ERP, HRIS, CRM, MDM, WMS hay hệ thống pháp lý khác.
- Ai được tạo/sửa và hệ thống nào chỉ nhận bản sao.
- Đồng bộ theo thời gian thực, theo lô hay theo sự kiện; xử lý xung đột ra sao.
- Khi nguồn gửi lỗi hoặc trễ, đơn vị có được tiếp tục giao dịch không; cơ chế tạm và đối soát thế nào.
- ID liên kết, thời điểm hiệu lực và lịch sử cần giữ.

Một global customer có thể được quản lý trong MDM, nhưng địa chỉ giao hóa đơn hoặc điều kiện tín dụng theo pháp nhân có thể do hệ thống nghiệp vụ địa phương quản lý. Nếu không xác định nguồn chuẩn theo **từng trường**, hệ thống có thể ghi đè dữ liệu hợp lệ hoặc tạo nhiều phiên bản mâu thuẫn.

## 6. Localization: những gì phải giữ theo địa phương?

Localization là điều chỉnh để hệ thống đáp ứng **luật, ngôn ngữ, tiền tệ, chứng từ và cách vận hành tại nơi hoạt động**. Cần phân biệt yêu cầu bắt buộc với thói quen cũ hoặc lựa chọn nội bộ.

### 6.1. Các nhóm yêu cầu bản địa hóa

| Nhóm | Câu hỏi cần xác minh | Ví dụ loại yêu cầu |
|---|---|---|
| **Kế toán/pháp định** | Hệ thống phải lập sổ và báo cáo theo chuẩn nào, kỳ nào? | Local chart of accounts, báo cáo pháp định, kỳ kế toán |
| **Thuế** | Loại giao dịch, đối tượng và địa điểm chịu thuế thế nào? | Tax code, thuế suất, khấu trừ, báo cáo thuế |
| **Hóa đơn/chứng từ** | Chứng từ phải có trường, định dạng, chữ ký hoặc kênh truyền nào? | Hóa đơn điện tử, số chứng từ, mẫu in/điện tử |
| **Ngân hàng/thanh toán** | Định dạng file, mã ngân hàng, phê duyệt và lịch chi trả ra sao? | Payment file, phương thức thanh toán, cut-off |
| **Ngôn ngữ/hiển thị** | Người dùng và cơ quan quản lý cần ngôn ngữ nào? | Nhãn, biểu mẫu, mô tả hàng, thông báo |
| **Tiền tệ/tỷ giá** | Đồng tiền giao dịch, chức năng, báo cáo và quy tắc tỷ giá? | Functional currency, exchange rate, revaluation |
| **Ngày/giờ/lịch** | Múi giờ, ngày nghỉ, lịch tài chính và định dạng ngày? | Time zone, calendar, định dạng ngày |
| **Nhân sự/lao động** | Có quy tắc địa phương nào ảnh hưởng phân quyền hoặc dữ liệu nhân viên? | Mã nhân viên, thời gian làm, dữ liệu được phép xử lý |
| **Bảo mật/quyền riêng tư** | Dữ liệu nào được lưu ở đâu, ai được truy cập và giữ bao lâu? | Phân vùng lưu trữ, quyền, thời hạn lưu giữ |
| **Thương mại/vận hành** | Có quy định về hàng hóa, kho, vận chuyển hoặc chứng từ chuyên ngành? | Lô/serial, chứng nhận, khai báo và hồ sơ |

Không suy đoán luật từ quốc gia hoặc từ chức năng mặc định của ERP. Mỗi yêu cầu pháp lý cần có **đơn vị áp dụng, nguồn quy định, ngày hiệu lực, người phụ trách pháp lý/thuế và cách kiểm thử**. Nếu chưa xác minh, để trạng thái OPEN và không coi cấu hình chung là đủ.

### 6.2. Global core và local extension trong bản địa hóa

Ví dụ quy trình AP:

- **Global core:** nhận hóa đơn, liên kết PO/GR, kiểm tra trùng, phê duyệt chênh lệch, ghi nhận công nợ, đối soát.
- **Local parameters:** mã thuế, ngôn ngữ, định dạng số chứng từ, tiền tệ và tài khoản local.
- **Local extension:** tích hợp cổng hóa đơn/nhà cung cấp hoặc mẫu chứng từ riêng nếu pháp luật yêu cầu.
- **Global reporting:** ánh xạ tài khoản/thuế địa phương sang group chart và chỉ tiêu báo cáo tập đoàn.

Một quy trình vẫn có thể thống nhất về **mục tiêu, điểm kiểm soát và dữ liệu báo cáo**, dù chứng từ hoặc bước kê khai khác nhau theo quốc gia.

### 6.3. Ma trận phân loại yêu cầu địa phương

| Phân loại | Ví dụ | Cách quyết định |
|---|---|---|
| **Legal mandatory** | Trường bắt buộc trên hóa đơn, kỳ báo cáo theo quy định | Bắt buộc đáp ứng; owner pháp lý xác nhận |
| **Tax/accounting policy** | Mapping tài khoản hoặc phân loại thuế theo pháp nhân | Group Tax/Finance và local Finance thống nhất |
| **Operational necessity** | Nhà máy cần quản lý lô và hạn dùng | Phân tích quy trình, rủi ro và hiệu quả |
| **Local preference** | Mẫu báo cáo riêng vì thói quen | Ưu tiên báo cáo chung hoặc tham số; chỉ mở rộng nếu có giá trị |
| **Legacy workaround** | Bảng tính/nhập liệu tay do hệ thống cũ thiếu tính năng | Xác định nguyên nhân, chuẩn hóa nếu phù hợp |

Không coi “địa phương đang làm như vậy” là bằng chứng pháp luật bắt buộc. Cần hỏi **nguồn yêu cầu và hậu quả nếu không đáp ứng**.

## 7. Thiết kế mô hình tổ chức đa pháp nhân

### 7.1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Tập đoàn (group)** | Đơn vị kiểm soát và báo cáo hợp nhất | An Việt Group |
| **Pháp nhân (legal entity)** | Tổ chức chịu trách nhiệm pháp lý/kế toán riêng | AV Manufacturing Ltd. |
| **Subsidiary** | Công ty con trong cấu trúc sở hữu tập đoàn | Công ty phân phối ở quốc gia khác |
| **Business unit** | Đơn vị quản lý hoạt động kinh doanh | Khối sản xuất, khối phân phối |
| **Branch/site** | Chi nhánh, nhà máy hoặc địa điểm vận hành | Nhà máy Bắc Ninh |
| **Warehouse/location** | Nơi quản lý hàng tồn | Kho nguyên liệu, kho thành phẩm |
| **Cost center/profit center** | Đơn vị theo dõi chi phí/lợi nhuận | Trung tâm chi phí bảo trì |

Không phải mọi chi nhánh hoặc kho là pháp nhân. Mô hình phải phản ánh **cấu trúc pháp lý thực tế**, quyền sở hữu giao dịch, trách nhiệm kê khai và yêu cầu báo cáo. Một kho có thể phục vụ nhiều đơn vị; một pháp nhân có thể có nhiều business unit và kho.

### 7.2. Mô hình báo cáo và kế toán

Tập đoàn thường cần phân biệt:

- **Local ledger/local chart:** ghi nhận và báo cáo theo yêu cầu pháp nhân.
- **Group chart of accounts:** hệ thống tài khoản chuẩn để hợp nhất và phân tích tập đoàn.
- **Mapping:** quan hệ một–một, nhiều–một hoặc phân tách tùy giao dịch giữa tài khoản local và group.
- **Currency:** tiền tệ giao dịch, tiền tệ chức năng của pháp nhân và tiền tệ báo cáo tập đoàn.
- **Intercompany:** bên bán/bên mua nội bộ, mã giao dịch, đối chiếu, loại trừ và xử lý chênh lệch.
- **Period/calendar:** kỳ kế toán, lịch khóa sổ, ngày hiệu lực và quy tắc chuyển đổi kỳ.

Mapping không nên chỉ là bảng quy đổi tài khoản. Cần ghi điều kiện theo **pháp nhân, loại giao dịch, thuế, sản phẩm và thời kỳ hiệu lực** khi cần. Mỗi thay đổi mapping phải được Finance phê duyệt và kiểm thử ảnh hưởng tới báo cáo lịch sử.

### 7.3. Giao dịch liên công ty (intercompany)

Khi một pháp nhân bán hàng hoặc dịch vụ cho pháp nhân khác, cần xác định:

1. Cùng một giao dịch được tạo ở hai bên bằng cách nào? ID giao dịch liên kết là gì?
2. Bên nào là chủ sở hữu giá, điều kiện thanh toán và ngày ghi nhận?
3. Khác biệt tiền tệ/tỷ giá, thuế và kỳ ghi nhận được xử lý ra sao?
4. Đối chiếu số dư, hóa đơn nội bộ, hàng đang vận chuyển và công nợ theo tần suất nào?
5. Ai giải quyết chênh lệch và ai phê duyệt điều chỉnh?
6. Dữ liệu nào được loại trừ khi hợp nhất và bằng chứng đối soát được lưu ở đâu?

Không giả định hệ thống tự loại trừ mọi giao dịch liên công ty chỉ vì đã có mã intercompany. Cần kiểm thử **cặp giao dịch hai pháp nhân**, tiền tệ, ngày ghi nhận, trạng thái và báo cáo hợp nhất.

## 8. Fit-gap: quyết định phần nào dùng chung, phần nào cần khác

### 8.1. Quy trình phân tích

1. Thu AS-IS của từng đơn vị đại diện, gồm chứng từ, dữ liệu, hệ thống, kiểm soát và biến thể.
2. So với global process template đã được thiết kế ở cấp tập đoàn.
3. Gắn từng khác biệt với nguồn: luật, hợp đồng, mô hình kinh doanh, hạ tầng, thói quen hoặc hạn chế hệ thống cũ.
4. Xác định rủi ro nếu dùng mẫu chung hoặc nếu giữ biến thể địa phương.
5. Chọn giải pháp có chi phí vòng đời và khả năng quản trị phù hợp.
6. Lấy xác nhận của global owner, local owner, Finance/Tax, Security và IT theo phạm vi.
7. Ghi quyết định, phiên bản, ngày hiệu lực, owner và các bài kiểm thử.

### 8.2. Thứ tự ưu tiên giải pháp

| Phương án | Khi nên chọn | Điều kiện kiểm soát |
|---|---|---|
| **Adopt global standard** | Khác biệt do thói quen, không có yêu cầu bắt buộc; quy trình chuẩn đáp ứng nhu cầu | Kế hoạch thay đổi, đào tạo, kiểm thử và owner |
| **Configure local parameter** | Cùng quy trình nhưng khác giá trị, biểu mẫu, lịch hoặc ngưỡng | Tham số theo pháp nhân, quản trị thay đổi, kiểm thử theo locale |
| **Use supported product capability** | Sản phẩm có chức năng chuẩn cho khác biệt | Xác nhận module/edition/license/version, PoC và bảo trì |
| **Integrate local service** | Yêu cầu địa phương do cổng thuế, ngân hàng hoặc dịch vụ chuyên biệt xử lý | API, bảo mật, retry, đối soát, owner hai đầu |
| **Approved extension** | Khác biệt bắt buộc hoặc giá trị rõ mà cấu hình chuẩn không đáp ứng | Thiết kế, chi phí, nâng cấp, tài liệu và test regression |
| **Temporary controlled workaround** | Chưa thể hoàn tất trước go-live nhưng có thể kiểm soát an toàn | Người duyệt, thời hạn, đối soát, xử lý lỗi và ngày loại bỏ |
| **Defer/out of scope** | Không cần cho đợt hiện tại hoặc chưa sẵn sàng | Ghi rõ tác động, cách vận hành tạm và ngày xem xét |

Thứ tự này là **nguyên tắc xem xét**, không phải thứ bậc cứng. Yêu cầu pháp lý có thể bắt buộc tích hợp hoặc extension ngay từ đầu. Không được dùng workaround thủ công để trì hoãn kiểm soát bắt buộc.

### 8.3. Ma trận quyết định khác biệt

| ID | Global template | Khác biệt địa phương | Nguồn khác biệt | Phương án | Quyết định |
|---|---|---|---|---|---|
| GAP-01 | P2P duyệt PO theo hạn mức | Pháp nhân A cần thêm cấp duyệt cho loại mua đặc thù | Chính sách tập đoàn/local | Tham số workflow theo loại giao dịch | Configure nếu không làm mất kiểm soát |
| GAP-02 | Dùng group chart | Pháp nhân B có tài khoản pháp định riêng | Yêu cầu kế toán địa phương | Local chart + mapping group | Legal/accounting mandatory |
| GAP-03 | Báo cáo công nợ chung | Đơn vị C cần mẫu hóa đơn/ngôn ngữ khác | Yêu cầu chứng từ địa phương | Local template/extension | Localized, vẫn giữ chỉ tiêu chung |
| GAP-04 | Mã sản phẩm global | Đơn vị D dùng mã hàng cũ | Lịch sử và hệ thống liên quan | Cross-reference local–global | Giữ mã địa phương có mapping |
| GAP-05 | Nhận hàng và ghi GR trong ERP | Kho thuê ngoài chưa có kết nối | Hạn chế tích hợp | Giao diện hoặc quy trình tạm có đối soát | Có owner, SLA, hạn loại bỏ |

Không để một gap chỉ có nhãn “local requirement”. Phải ghi **nguồn yêu cầu, hậu quả, giải pháp, chi phí, người quyết định và điều kiện nghiệm thu**.

## 9. Governance: ai quyết định global và local?

### 9.1. Cấu trúc quản trị mẫu

| Vai trò | Trách nhiệm |
|---|---|
| **Executive sponsor/Steering Committee** | Mục tiêu, ngân sách, thứ tự rollout, quyết định ngoại lệ lớn và rủi ro được chấp nhận |
| **Global Process Owner (GPO)** | Quy trình chuẩn, KPI, ngoại lệ toàn tập đoàn và phê duyệt thay đổi nghiệp vụ |
| **Global Data Owner** | Định nghĩa, chất lượng, mã toàn cục, nguồn chuẩn và quy tắc quản trị dữ liệu |
| **Design Authority / Global Template Board** | Phê duyệt thiết kế, cấu hình dùng chung, extension và thay đổi ảnh hưởng nhiều đơn vị |
| **Local Process Owner** | Xác nhận luật/quy trình địa phương, nhân sự, biến thể và mức sẵn sàng |
| **Local Data Steward** | Làm sạch, mapping, tạo/sửa dữ liệu local và xử lý lỗi |
| **Global IT/Enterprise Architecture** | Kiến trúc, tích hợp, bảo mật, môi trường, khả năng nâng cấp và vận hành |
| **Finance/Tax/Legal/Security** | Xác nhận yêu cầu pháp định, thuế, hợp đồng, quyền riêng tư và kiểm soát |
| **Rollout Lead/PMO** | Kế hoạch đợt, phụ thuộc, issue, rủi ro, cutover và theo dõi tiến độ |
| **Key User/Change Lead** | UAT, đào tạo, truyền thông, hỗ trợ và phản hồi sau go-live |

Không để **nhà cung cấp ERP** tự quyết định ngoại lệ nghiệp vụ thay chủ sở hữu tập đoàn. Nhà cung cấp tư vấn khả năng sản phẩm và chi phí; quyết định về chính sách, dữ liệu và mức rủi ro thuộc tổ chức.

### 9.2. Ma trận quyết định

| Loại quyết định | Local owner | Global owner/design authority | Finance/Tax/Legal/Security | Sponsor |
|---|---|---|---|---|
| Tham số hiển thị/ngôn ngữ trong giới hạn chuẩn | R | A/C theo chuẩn | C nếu liên quan pháp định | I |
| Thay đổi định nghĩa global item/customer | R/C | A | C theo dữ liệu | I |
| Thay đổi quy trình/kiểm soát toàn tập đoàn | C | A/R | C | I hoặc A nếu tác động lớn |
| Khác biệt thuế/chứng từ bắt buộc địa phương | R | C | A | I |
| Extension riêng có tác động nâng cấp | C | A | C | I/A nếu vượt ngưỡng ngân sách |
| Chấp nhận rủi ro tạm thời | R đề xuất | C | C/A theo chính sách | A theo mức thẩm quyền |
| Thay đổi lịch/đợt rollout lớn | C | R | C | A |

RACI chi tiết phải được tổ chức phê duyệt; bảng trên là mẫu để xác định đường quyết định. Mỗi quyết định cần một người **Accountable** rõ ràng, tránh tình trạng global và local cùng nghĩ bên kia sẽ chịu trách nhiệm.

### 9.3. Cơ chế quản lý ngoại lệ

Một yêu cầu khác mẫu phải có hồ sơ:

- Mã ngoại lệ, đơn vị và quy trình bị ảnh hưởng.
- Mô tả global template và khác biệt hiện tại.
- Nguồn yêu cầu: luật, hợp đồng, nghiệp vụ, vận hành hay hệ thống cũ.
- Bằng chứng, ngày hiệu lực, phạm vi áp dụng và rủi ro nếu không đáp ứng.
- Phương án thay thế, ảnh hưởng tới dữ liệu, quyền, tích hợp, chi phí và nâng cấp.
- Chủ sở hữu, người phê duyệt, thời hạn, tiêu chí kiểm thử và ngày xem xét lại.

Ngoại lệ được chấp nhận phải có **version và phạm vi**. Một local extension được duyệt cho pháp nhân A không tự động áp dụng cho B. Khi quy định địa phương thay đổi hoặc sản phẩm có chức năng chuẩn mới, phải đánh giá lại và có thể loại bỏ extension.

## 10. Chiến lược rollout nhiều đơn vị

### 10.1. Các mô hình rollout

| Mô hình | Cách triển khai | Ưu điểm | Rủi ro/điều kiện |
|---|---|---|---|
| **Big bang toàn tập đoàn** | Các đơn vị chuyển đồng thời | Một mốc kiến trúc/vận hành, tránh chạy song song lâu | Rủi ro tập trung cao, cần dữ liệu và tổ chức rất sẵn sàng |
| **Pilot + waves** | Một hoặc vài đơn vị đại diện chạy trước, sau đó triển khai từng đợt | Học từ pilot, giảm rủi ro mở rộng, cải tiến template | Phải quản lý phiên bản mẫu và tránh các wave lệch nhau |
| **Country/region waves** | Triển khai theo cụm quốc gia/khu vực | Có thể gom localization và hỗ trợ cùng múi giờ | Ranh giới pháp nhân và quy trình có thể không trùng địa lý |
| **Process waves** | Triển khai theo nhóm quy trình | Phù hợp khi một số quy trình dùng chung nhanh hơn | Có thể phải vận hành song song ERP và hệ thống cũ |
| **Entity-by-entity** | Mỗi pháp nhân là một đợt | Dễ xác định owner và phạm vi cutover | Có thể kéo dài, tốn chi phí hỗ trợ nhiều phiên bản |

Không có một mô hình tối ưu cho mọi tập đoàn. Lựa chọn dựa trên mức phụ thuộc liên công ty, độ phức tạp localization, khối lượng dữ liệu, năng lực đội rollout, thời hạn hợp đồng cũ và khả năng chạy song song.

### 10.2. Tiêu chí chọn đơn vị pilot

Pilot nên là đơn vị **đủ đại diện để thử lõi dùng chung** nhưng có khả năng quản lý rủi ro. Đánh giá:

- Có các quy trình trọng tâm và ngoại lệ phổ biến của tập đoàn không?
- Dữ liệu chủ và giao dịch có chất lượng đủ để chuyển thử không?
- Có process owner, key user và lãnh đạo đơn vị cam kết không?
- Hạ tầng, tích hợp, thiết bị và hệ thống cũ có sẵn sàng không?
- Có localization quan trọng để kiểm chứng sớm không?
- Có thể cung cấp phản hồi và nguồn lực hỗ trợ các wave sau không?

Không nhất thiết chọn đơn vị lớn nhất hoặc dễ nhất. Nếu pilot quá đơn giản, mẫu có thể thất bại khi triển khai ở nhà máy, pháp nhân có yêu cầu thuế riêng hoặc đơn vị có khối lượng giao dịch lớn.

### 10.3. Chu kỳ triển khai mẫu

~~~mermaid
flowchart TD
    A[Khảo sát các đơn vị và yêu cầu pháp định] --> B[Thiết kế global template]
    B --> C[Phê duyệt global core và local variation]
    C --> D[Chuẩn bị pilot: dữ liệu, tích hợp, quyền, đào tạo]
    D --> E[Pilot SIT/UAT và cutover]
    E --> F{Đạt tiêu chí go-live?}
    F -->|Không| G[Khắc phục, cập nhật template và diễn tập lại]
    G --> E
    F -->|Có| H[Go-live và hypercare pilot]
    H --> I[Đánh giá KPI, issue, chi phí và bài học]
    I --> J[Đóng băng phiên bản template cho wave kế]
    J --> K[Rollout các đơn vị theo readiness]
    K --> L[Theo dõi, kiểm soát phiên bản và cải tiến liên tục]
~~~

Sau pilot, không sao chép cấu hình một cách máy móc. Cần phân loại phản hồi thành **lỗi thiết kế global**, **thiếu localization**, **dữ liệu local**, **vấn đề đào tạo** hoặc **đề xuất tiện ích**; chỉ thay global template khi có tác động được đánh giá và phê duyệt.

## 11. Quản lý phiên bản global template

### 11.1. Vì sao cần versioning?

Nếu wave 1 dùng mẫu 1.0, wave 2 dùng 1.2 và wave 3 dùng cấu hình riêng không có tài liệu, tập đoàn có thể không còn khả năng so sánh số liệu hoặc hỗ trợ thống nhất. Mỗi thay đổi về quy trình, dữ liệu, role, API, báo cáo hoặc cấu hình cần được ghi vào **template release**.

Một hồ sơ version nên có:

- Version ID, ngày hiệu lực, người phê duyệt và lý do thay đổi.
- Quy trình/phân hệ/dữ liệu/role/giao diện bị ảnh hưởng.
- Danh sách pháp nhân đang sử dụng version đó.
- Thay đổi bắt buộc, tham số local, extension và cách nâng cấp.
- Bộ kiểm thử hồi quy, kết quả và lỗi còn mở.
- Kế hoạch chuyển đổi dữ liệu/cấu hình, truyền thông và đào tạo.

### 11.2. Quản lý thay đổi theo cấp

| Cấp thay đổi | Ví dụ | Phê duyệt/kiểm soát |
|---|---|---|
| **Global core** | Sửa luồng P2P, SoD, group chart, định nghĩa global item | Global process/data owner + design authority |
| **Local parameter** | Thay ngưỡng, mẫu chứng từ hoặc lịch theo pháp nhân | Local owner trong giới hạn được ủy quyền; lưu cấu hình và test |
| **Local extension** | Thêm giao diện với cổng địa phương | Design authority, kiến trúc, security và owner địa phương |
| **Release/upgrade** | Cập nhật phiên bản ERP, thay API/template import | IT/architecture, regression test, rollout plan |
| **Emergency change** | Sửa lỗi chặn giao dịch nghiêm trọng | Phê duyệt khẩn theo chính sách, log và hậu kiểm độc lập |

Không để một thay đổi local ảnh hưởng global core mà không qua kiểm soát. Cũng không nên yêu cầu design authority toàn cầu duyệt mọi thay đổi nhỏ không có tác động chung; cần **ranh giới ủy quyền** rõ để tránh tắc nghẽn.

## 12. Dữ liệu và tích hợp trong rollout nhiều pháp nhân

### 12.1. Chuẩn bị dữ liệu theo từng đơn vị

Mỗi wave cần một **data readiness pack**:

| Hạng mục | Kiểm tra |
|---|---|
| Cấu trúc pháp nhân/đơn vị | Mã, quan hệ, ngày hiệu lực, mapping báo cáo |
| Khách hàng/nhà cung cấp | ID toàn cục, local ID, mã pháp lý, trùng và trạng thái |
| Hàng hóa/đơn vị tính | Mã global/local, UoM, quy đổi, nhóm hàng và thuộc tính |
| Tài khoản và số dư | Local-to-group mapping, kỳ, tiền tệ, số dư đầu kỳ |
| Giao dịch mở | PO, đơn bán, GR, hóa đơn, công nợ, thanh toán chưa hoàn tất |
| Thuế và chứng từ | Mã, biểu mẫu, trạng thái pháp lý, trường bắt buộc và kỳ hiệu lực |
| Người dùng/quyền | Danh sách nhân viên, role, data scope, approver và SoD |
| Đối soát | Số lượng, tổng tiền theo tiền tệ/pháp nhân, trạng thái, ngoại lệ và người ký |

Không nạp dữ liệu global bằng cách ghi đè dữ liệu local chưa xác minh. Cần có **mapping và quyết định survivorship**: khi hai đơn vị có hai bản ghi khác nhau cho cùng đối tượng, trường nào là global, trường nào giữ theo pháp nhân, ai quyết định hợp nhất.

### 12.2. Tích hợp tập đoàn và địa phương

Kiến trúc tích hợp cần chỉ ra:

- Hệ thống nào là nguồn chuẩn của từng dữ liệu.
- Giao diện global (MDM, consolidation, group reporting) và giao diện local (ngân hàng, thuế, hóa đơn, logistics).
- ID/correlation ID, tần suất, cơ chế retry/idempotency, quản lý lỗi và đối soát.
- Chủ sở hữu dữ liệu nguồn/đích, SLA, thời gian hỗ trợ và điều kiện khi hệ thống ngoài gián đoạn.
- Cách cô lập lỗi một pháp nhân để không làm dừng giao dịch của các pháp nhân khác, nếu kiến trúc cho phép.

Một lỗi ở cổng hóa đơn địa phương không nên tự động làm ngừng toàn bộ quy trình mua hàng toàn tập đoàn; cần thiết kế hàng đợi lỗi và quy trình dự phòng hợp lệ. Tuy nhiên, không được ghi nhận hóa đơn hoặc kê khai trái yêu cầu chỉ để duy trì thông lượng.

### 12.3. Kiểm soát liên công ty và hợp nhất

Trước khi mở một wave mới, cần kiểm thử:

- Mã đối tác intercompany hai chiều khớp nhau.
- Số dư phải thu/phải trả nội bộ đối soát được theo kỳ và tiền tệ.
- Chênh lệch do thời điểm ghi nhận, tỷ giá hoặc thuế có quy trình xử lý.
- Dữ liệu phục vụ loại trừ hợp nhất có ID giao dịch và mapping.
- Báo cáo group và local có thể truy ngược về sổ chi tiết nguồn.

Đối soát liên công ty không chỉ là so tổng hai bên; phải xác định **giao dịch nào tạo ra chênh lệch**, bên chịu trách nhiệm, trạng thái và hạn xử lý.

## 13. Cutover và hỗ trợ theo từng wave

### 13.1. Điều kiện sẵn sàng go-live

Mỗi pháp nhân cần ký xác nhận theo phạm vi:

- Quy trình global core và local variation đã được phê duyệt.
- Module/feature/role và cấu hình đúng version template.
- Dữ liệu master, số dư, chứng từ mở đã nạp thử và đối soát.
- Tích hợp với hệ thống global/local được kiểm thử, có giám sát lỗi.
- Người dùng, approver, role, thiết bị và quyền dữ liệu đã sẵn sàng.
- SIT/UAT có đường đi chuẩn, ngoại lệ, SoD, tích hợp và tình huống âm tính.
- Kế hoạch cutover, chạy song song, phương án quay lui và người trực hỗ trợ được diễn tập.
- Các rủi ro còn mở được phân loại, có người phê duyệt và biện pháp kiểm soát.

### 13.2. Bộ hồ sơ cutover theo pháp nhân

| Thành phần | Nội dung |
|---|---|
| Scope/version | Đơn vị, quy trình, module, local extensions và version template |
| Data | Snapshot, số lượng, số dư, giao dịch mở, mapping và báo cáo đối soát |
| Access | Danh sách user, role, approver, tài khoản tích hợp, quyền tạm |
| Interface | Trạng thái queue, lịch dừng/mở, retry, xác nhận nguồn–đích |
| Operations | Thời điểm freeze, xử lý giao dịch đang mở, lịch làm việc và người trực |
| Decision | Go/no-go, owner, người duyệt, rủi ro chấp nhận và tiêu chí rollback |
| Hypercare | Kênh tiếp nhận, phân loại ticket, SLA và điều kiện kết thúc |

Không sử dụng một checklist chung mà không có **trạng thái theo pháp nhân/kho/địa điểm**. Một pháp nhân có thể sẵn sàng, trong khi pháp nhân khác còn thiếu dữ liệu hoặc quyền truy cập.

### 13.3. Theo dõi sau go-live

Đo ít nhất:

- Tỷ lệ giao dịch đi qua global process template.
- Số và loại local exceptions còn tồn tại.
- Chênh lệch đối soát liên công ty.
- Chất lượng master data và tỷ lệ trùng/mã chưa mapping.
- Số ticket tích hợp, lỗi nạp, quyền và đào tạo.
- Thời gian xử lý P2P/O2C/R2R theo pháp nhân.
- Mức sử dụng báo cáo chung và khả năng truy ngược dữ liệu.

Nếu một đơn vị phải dùng workaround thường xuyên, cần xem lại **mẫu chung có phù hợp không**, thay vì chỉ yêu cầu người dùng tuân thủ tốt hơn. Ngược lại, nếu ngoại lệ do thói quen cũ mà không có lý do bắt buộc, cần quản lý thay đổi để đưa đơn vị về global core.

## 14. Ví dụ thực hành: tập đoàn có ba pháp nhân

> **Tình huống giả định:** An Việt Group có ba pháp nhân: **AV-VN-MFG** (sản xuất tại Việt Nam), **AV-VN-DIST** (phân phối tại Việt Nam) và **AV-TH-SALES** (bán hàng tại Thái Lan). Đợt 1 triển khai hai pháp nhân Việt Nam; pháp nhân Thái Lan dự kiến vào đợt 2. Tập đoàn cần báo cáo hợp nhất, kiểm soát mua hàng, tồn kho và công nợ. Các dữ kiện chỉ dùng để học thiết kế; yêu cầu pháp lý địa phương phải được chuyên gia có thẩm quyền xác nhận.

### 14.1. Đề xuất global core

| Quy trình/dữ liệu | Global core đề xuất | Khác biệt/biến thể |
|---|---|---|
| P2P | PR, phê duyệt theo hạn mức, PO, đối chiếu, AP, kiểm soát nhà cung cấp | Mua nguyên vật liệu nhà máy có kiểm tra chất lượng; mua dịch vụ văn phòng không có GR kho |
| Inventory | Global item ID, UoM, quy tắc nhập/xuất/chuyển, kiểm kê | Nhà máy quản lý lô; đơn vị phân phối quản lý nhiều kho/điểm giao |
| R2R | Group chart, kỳ báo cáo, đối soát, lịch khóa sổ | Local statutory chart, thuế và báo cáo theo pháp nhân |
| Supplier | Global party ID, trạng thái và đánh giá | Mã đăng ký, tài khoản ngân hàng, điều kiện thanh toán, thuế |
| Customer | Global party ID, phân loại và điều khoản chung | Địa chỉ hóa đơn, thuế và điều kiện tín dụng theo pháp nhân |
| Security | Role catalog, SoD, nguyên tắc least privilege | User scope theo pháp nhân, kho, vai trò và thẩm quyền local |
| Intercompany | Mã đối tác, ID giao dịch, đối soát hai chiều | Tiền tệ, thuế, thời điểm ghi nhận và mapping theo cặp pháp nhân |

### 14.2. Quyết định rollout

| Đơn vị | Đợt | Phạm vi | Điều kiện riêng cần chuẩn bị |
|---|---|---|---|
| **AV-VN-MFG** | Pilot/đợt 1 | P2P, Inventory, R2R, lô nguyên liệu và thành phẩm | Kiểm tra chất lượng, lô, sản xuất nếu nằm trong scope; dữ liệu kho/đơn vị tính |
| **AV-VN-DIST** | Đợt 1 sau pilot hoặc wave kế tiếp | P2P, Inventory, O2C, AR và R2R | Nhiều kho, giao hàng, điều chuyển và tích hợp vận tải |
| **AV-TH-SALES** | Đợt 2 | Sales/O2C, AR, R2R và quy trình mua cần thiết | Bản địa hóa chứng từ/thuế/ngân hàng, ngôn ngữ, tiền tệ, timezone, pháp lý dữ liệu |

Đây là một **phương án giả định**; thứ tự thực tế phải dựa trên mức sẵn sàng, phụ thuộc liên công ty và khả năng hỗ trợ. Không triển khai AV-TH-SALES chỉ vì đã có global core; cần hoàn thành fit-gap, localization, dữ liệu và kiểm thử riêng.

### 14.3. Quyết định dữ liệu dùng chung

| Đối tượng | Định nghĩa toàn cục | Dữ liệu theo pháp nhân |
|---|---|---|
| Item | Global item ID, nhóm hàng, UoM chuẩn | Mã địa phương, lô/serial, tax category, trạng thái bán/mua |
| Supplier | Global party ID, phân loại, trạng thái | Mã đăng ký, tài khoản ngân hàng, điều kiện thanh toán, thuế |
| Customer | Global party ID và quan hệ tập đoàn | Mã số thuế, địa chỉ, hạn mức và đồng tiền giao dịch |
| Account | Group account và báo cáo tập đoàn | Local statutory account và mapping có hiệu lực |
| Warehouse | Global location ID và loại kho | Địa chỉ, sublocation, bin, điều kiện lưu trữ |
| Employee/user | Global person ID và role catalog | Mã nhân viên local, pháp nhân, scope kho và quyền duyệt |

**Quyết định quan trọng:** AV-VN-MFG và AV-VN-DIST có thể mua cùng một nhà cung cấp toàn cục nhưng cần hai hồ sơ supplier theo pháp nhân nếu điều kiện thuế, hợp đồng hoặc tài khoản thanh toán khác nhau. Cùng một item ID không có nghĩa mọi đơn vị đều dùng chung giá, đơn vị mua hoặc thuế suất.

### 14.4. Ma trận khác biệt và cách xử lý

| Gap | Nơi phát sinh | Phân tích nguồn | Cách xử lý đề xuất | Người xác nhận |
|---|---|---|---|---|
| GAP-AV-01: kiểm tra lô khi nhận hàng | AV-VN-MFG | Yêu cầu chất lượng và truy xuất | Local/process extension hoặc chức năng chuẩn đã xác minh; giữ ID item global | Supply Chain + Quality |
| GAP-AV-02: mã tài khoản pháp định khác | AV-VN-DIST | Yêu cầu kế toán theo pháp nhân | Local chart + mapping group chart | Local Controller + Group Controller |
| GAP-AV-03: chứng từ/thuế tại Thái Lan | AV-TH-SALES | Pháp lý địa phương cần xác minh | Localize mẫu/thuế/tích hợp sau khi có xác nhận chuyên môn | Local Tax/Legal |
| GAP-AV-04: mã nhà cung cấp trùng | Cả hai pháp nhân VN | Hai mã local cùng một global party | Hợp nhất global ID, giữ local ID và mapping | Group Procurement + Data Steward |
| GAP-AV-05: đối soát bán nội bộ | MFG ↔ DIST | Giao dịch liên công ty | ID intercompany, hai chiều chứng từ, đối soát và xử lý lệch | Finance hai pháp nhân |

### 14.5. Bài tập cho người học

**Đề bài:**

1. Chọn ba quy trình nên đưa vào global core trước và giải thích vì sao.
2. Với GAP-AV-03, liệt kê bằng chứng cần thu thập trước khi chốt thiết kế localization.
3. Nếu AV-VN-MFG và AV-VN-DIST có hai mã supplier khác nhau nhưng cùng một đối tác, thiết kế cách quản lý global ID và local record.
4. Đề xuất ít nhất bốn điều kiện go-live cho AV-TH-SALES ở đợt 2.
5. Xác định ai phê duyệt một thay đổi global chart và ai xác nhận một trường địa chỉ thuế địa phương.

**Gợi ý tự đối chiếu:**

1. P2P, R2R và quản trị dữ liệu chủ thường có giá trị cao do liên quan kiểm soát, công nợ, báo cáo và dữ liệu nhiều đơn vị; Inventory cũng có thể là ưu tiên nếu tập đoàn quản lý tồn tập trung. Cần dựa trên phạm vi kinh doanh thực tế.
2. Nguồn luật/chính sách hiện hành, loại giao dịch và pháp nhân áp dụng, mẫu chứng từ được phê duyệt, cơ quan/đối tác liên quan, phiên bản ERP/feature, yêu cầu lưu giữ, người phụ trách pháp lý và kịch bản test.
3. Tạo một **global party ID** đại diện đối tác; giữ hai local supplier IDs gắn với từng pháp nhân, tài khoản ngân hàng/thuế/điều kiện thanh toán theo phạm vi và ngày hiệu lực. Không gộp trường pháp lý khác nhau thành một giá trị chung.
4. Hoàn tất fit-gap/localization, dữ liệu master và số dư/chứng từ mở, tích hợp, role/SoD, UAT pháp định, đào tạo, cutover rehearsal và phê duyệt go/no-go.
5. Group Controller hoặc global data owner được chỉ định phê duyệt global chart; Local Tax/Finance owner xác nhận địa chỉ thuế theo chính sách và quy trình local, có tham vấn Legal khi cần.

## 15. Sai lầm thường gặp khi xây mẫu toàn tập đoàn

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Coi mọi đơn vị phải có quy trình giống hệt | Không đáp ứng mô hình kinh doanh/luật địa phương | Tách global core, tham số local và approved extension |
| Cho phép mỗi đơn vị tùy biến tùy ý | Phân mảnh template, tăng chi phí hỗ trợ | Design authority, versioning và exception register |
| Chuẩn hóa mã nhưng không chuẩn hóa định nghĩa | Dữ liệu cùng mã nhưng ý nghĩa khác nhau | Data dictionary, UoM, owner và rule chất lượng |
| Gộp mọi hồ sơ supplier/customer | Mất khác biệt pháp lý và điều kiện theo pháp nhân | Global party ID + local records |
| Dùng một group chart để thay toàn bộ sổ local | Không đáp ứng báo cáo pháp định | Local chart + mapping được Finance phê duyệt |
| Cho rằng local requirement là thói quen phải giữ | Mẫu phình to, khó nâng cấp | Xác minh nguồn và hậu quả nếu không đáp ứng |
| Cho rằng phần mềm tự đáp ứng luật | Rủi ro pháp lý và chứng từ sai | Chuyên gia địa phương xác nhận, PoC và kiểm thử |
| Pilot ở đơn vị quá đơn giản | Không phát hiện vấn đề ở nhà máy/kho/pháp nhân phức tạp | Chọn pilot đại diện và kiểm thử localization sớm |
| Rollout wave dùng template không cùng version | Khó so sánh, hỗ trợ và báo cáo | Version control, release note và regression test |
| Không có owner dữ liệu local/global | Dữ liệu lỗi không ai xử lý | RACI, data owner/steward và SLA |
| Cutover chỉ kiểm tổng số | Thiếu quan hệ, trạng thái và quyền của chứng từ mở | Đối soát theo object, trạng thái, tiền tệ và case |
| Xem rollout hoàn tất khi go-live | Không theo dõi adoption, exception và giá trị | Hypercare, KPI và review sau go-live |

## 16. Checklist hoàn thành thiết kế global template

- [ ] Phạm vi pháp nhân, business unit, địa điểm, quy trình và đợt rollout đã được xác định.
- [ ] Quy trình global core có process owner, đầu vào/đầu ra, vai trò, ngoại lệ và kiểm soát.
- [ ] Những phần được phép cấu hình local, extension, workaround và deferred có tiêu chí rõ.
- [ ] Các khác biệt địa phương có nguồn, ngày hiệu lực, người xác nhận pháp lý/thuế và cách kiểm thử.
- [ ] Mô hình dữ liệu global/local có ID, data dictionary, mapping, owner, steward và nguồn chuẩn.
- [ ] Quy tắc trùng lặp, chất lượng, ngày hiệu lực và audit trail được định nghĩa.
- [ ] Cấu trúc pháp nhân, chart of accounts, tiền tệ, intercompany và consolidation đã được xác nhận.
- [ ] RACI và design authority quy định rõ ai có quyền phê duyệt global change/local exception.
- [ ] Có fit-gap register, quyết định, chi phí, rủi ro, version và owner cho từng khác biệt.
- [ ] Lựa chọn pilot/waves dựa trên readiness, phụ thuộc và mức đại diện.
- [ ] Template có version, regression test, release notes và kế hoạch nâng cấp.
- [ ] Mỗi pháp nhân có data readiness, quyền, tích hợp, UAT, cutover và hypercare plan.
- [ ] Điều kiện go/no-go theo pháp nhân, không chỉ theo toàn dự án.
- [ ] KPI sau go-live đo mức dùng mẫu, ngoại lệ, chất lượng dữ liệu, đối soát và hiệu quả.

**Điểm cốt lõi:** Một mẫu triển khai toàn tập đoàn tốt thống nhất **quy trình, định nghĩa dữ liệu, kiểm soát và cách quản trị**, đồng thời cho phép những khác biệt địa phương có căn cứ được xử lý minh bạch. Muốn rollout nhiều pháp nhân bền vững, phải biết rõ **điều gì là global core, điều gì là local requirement, ai quyết định, dữ liệu thuộc ai và mỗi wave chứng minh mức sẵn sàng bằng cách nào**.
