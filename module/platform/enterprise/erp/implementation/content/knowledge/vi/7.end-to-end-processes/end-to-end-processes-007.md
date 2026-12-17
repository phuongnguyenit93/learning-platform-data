# Quy trình dự án, dịch vụ hoặc nhân sự khi thuộc phạm vi

## 1. Vị trí của các quy trình này trong triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, việc lập kế hoạch và triển khai ERP bao gồm khảo sát hiện trạng, phân tích chênh lệch (fit-gap), thiết kế quy trình đích, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành. Không phải dự án nào cũng triển khai phân hệ quản lý dự án, quản lý dịch vụ hay quản trị nhân sự. Những quy trình này chỉ được đưa vào phạm vi khi có nhu cầu nghiệp vụ, sản phẩm bàn giao, chủ sở hữu và quyết định phê duyệt tương ứng.

**Quy trình xuyên suốt (end-to-end process)** là chuỗi hoạt động bắt đầu từ một sự kiện nghiệp vụ, đi qua nhiều vai trò hoặc hệ thống và kết thúc bằng kết quả có thể kiểm chứng. Chẳng hạn, yêu cầu dịch vụ chỉ hoàn tất khi đã được thực hiện, xác nhận, hạch toán hoặc lập hóa đơn khi cần, và cập nhật trạng thái chăm sóc khách hàng. Nếu chỉ kiểm tra màn hình tạo phiếu dịch vụ mà bỏ qua kho, tài chính và hợp đồng, dự án chưa chứng minh quy trình chạy xuyên suốt.

Ba chuỗi quy trình thường được xem xét có điều kiện:

| Nhóm quy trình | Chuỗi tham khảo | Điều kiện đưa vào phạm vi |
|---|---|---|
| **Dự án (Project-to-Cash / Project-to-Completion)** | Mở dự án → lập ngân sách và nguồn lực → mua sắm/ghi nhận công → theo dõi tiến độ và chi phí → nghiệm thu mốc → lập hóa đơn/thu tiền nếu có → đóng dự án. | Doanh nghiệp quản lý giao hàng, thi công, tư vấn, lắp đặt hoặc chi phí/doanh thu theo dự án trong ERP. |
| **Dịch vụ (Service-to-Resolution / Service-to-Cash)** | Tiếp nhận yêu cầu → phân loại bảo hành/hợp đồng → điều phối nhân sự/vật tư → thực hiện → xác nhận → tính phí nếu có → đóng yêu cầu. | ERP hoặc hệ thống tích hợp quản lý dịch vụ sau bán, bảo trì, xử lý sự cố hay hợp đồng dịch vụ. |
| **Nhân sự (Hire-to-Retire, theo phạm vi chọn)** | Nhu cầu nhân sự → tiếp nhận → dữ liệu nhân viên, tổ chức → phân công/giờ công, nghỉ phép hoặc lương nếu có → thay đổi công việc → nghỉ việc, thu hồi quyền. | Phạm vi dự án bao gồm HR, chấm công, phân bổ nguồn lực hoặc tích hợp hồ sơ nhân viên với ERP. |

Tên chuỗi là **quy ước mô tả**, không phải quy định bắt buộc về tên phân hệ hay tính năng trong mọi ERP. Một hệ thống có thể quản lý nghiệp vụ trong các phân hệ riêng, một hệ thống ngoài ERP hoặc kết hợp nhiều hệ thống.

**Phân biệt hai ý nghĩa của từ “dự án”:** quản lý *dự án triển khai ERP* là công việc điều phối kế hoạch, đối tác, nguồn lực và nghiệm thu của đội triển khai. *Quy trình quản lý dự án trong ERP* là nghiệp vụ hằng ngày của doanh nghiệp vận hành, chẳng hạn theo dõi hợp đồng thi công, chi phí, phân bổ công hoặc ghi nhận doanh thu theo dự án khách hàng. Hai hoạt động có thể dùng cấu trúc WBS và báo cáo tương tự, nhưng phạm vi hệ thống, chủ dữ liệu và đối tượng nghiệm thu khác nhau.

## 2. Quyết định có thuộc phạm vi hay không

Không bắt đầu thiết kế chi tiết chỉ dựa trên tên một phân hệ. Nhóm dự án nên tổ chức workshop với chủ quy trình, tài chính, IT, nhân sự và đối tác triển khai để mô tả **đầu vào, đầu ra và điểm giao liên phòng ban**.

### 2.1. Bộ câu hỏi xác định phạm vi

1. **Sự kiện khởi phát là gì?** Hợp đồng dự án được ký, phiếu yêu cầu dịch vụ được ghi nhận hay nhân viên mới có ngày bắt đầu làm việc?
2. **Kết quả cuối cùng là gì?** Dự án đã nghiệm thu và đối soát chi phí, yêu cầu dịch vụ đã giải quyết và được xác nhận, hay quyền truy cập của nhân viên nghỉ việc đã bị thu hồi?
3. **Những đơn vị nào tham gia?** Kinh doanh, PM dự án giao hàng, kho, mua sắm, kế toán, dịch vụ khách hàng, HR, an ninh và IT?
4. **ERP phải làm những bước nào?** Bước nào do hệ thống chuyên dụng khác thực hiện và kết quả được trao đổi bằng API, tệp hay tác vụ thủ công?
5. **Dữ liệu gốc và hệ thống chủ là gì?** Ai tạo và quản lý khách hàng, hợp đồng, nhân viên, vật tư, bảng chấm công, mã dự án, tài khoản kế toán?
6. **Những quyết định, phê duyệt và kiểm soát nào bắt buộc?** Ai được điều chỉnh ngân sách, đóng phiếu dịch vụ, đổi vai trò nhân viên, phát sinh chi phí hay tạo hóa đơn?
7. **Tiêu chí nghiệm thu là gì?** Cần chứng minh những tình huống nghiệp vụ và báo cáo liên phòng ban nào ở mức đầu-cuối?

### 2.2. Ghi rõ ba trạng thái phạm vi

| Trạng thái | Cách diễn giải đúng | Ví dụ |
|---|---|---|
| **Trong phạm vi** | Có đầu ra, vai trò, thiết kế, tích hợp, dữ liệu, kiểm thử và tiêu chí chấp nhận rõ. | Quản lý chi phí và nghiệm thu mốc dự án khách hàng trong ERP đợt 1. |
| **Ngoài phạm vi** | Đã được phê duyệt loại khỏi đợt triển khai, có chủ sở hữu xử lý phần phụ thuộc còn lại. | Payroll xử lý ở ứng dụng HR hiện hữu; ERP chỉ nhận mã nhân viên và số tiền tổng hợp theo giao diện đã chốt. |
| **Chưa quyết định/đề xuất thay đổi** | Chưa có cơ sở cam kết; cần chủ quyết định, hạn và phân tích tác động. | Đề xuất bảo trì hiện trường bằng ứng dụng di động bổ sung sau khi chốt thiết kế. |

Nếu một chuỗi **không** thuộc phạm vi, vẫn phải nêu các điểm giao ảnh hưởng ERP. Ví dụ, không triển khai HR không có nghĩa có thể bỏ qua người chịu trách nhiệm cung cấp mã nhân viên cho bảng công dự án; không triển khai quản lý dịch vụ trong ERP không có nghĩa bỏ qua hóa đơn dịch vụ và dữ liệu kế toán liên quan.

## 3. Quy trình dự án trong ERP: từ hợp đồng đến hoàn thành

Quy trình dự án phù hợp với doanh nghiệp có hợp đồng thi công, tư vấn, triển khai dịch vụ, lắp đặt hoặc dự án nội bộ cần kiểm soát ngân sách. Tùy mô hình, chuỗi có thể kết thúc ở **hoàn thành và quyết toán chi phí**, hoặc mở rộng đến **lập hóa đơn, thu tiền và đối chiếu công nợ**.

### 3.1. Luồng nghiệp vụ chuẩn

| Bước | Tác nhân chủ trì | Đầu vào → hoạt động → đầu ra | Điểm kiểm soát |
|---|---|---|---|
| 1. Khởi tạo dự án | Kinh doanh/PM nghiệp vụ | Hợp đồng hoặc quyết định đầu tư → tạo mã dự án, khách hàng, đơn vị chịu trách nhiệm → hồ sơ dự án. | Phân loại dự án nội bộ hay dự án bán cho khách; không tự tạo điều khoản thanh toán. |
| 2. Thiết lập cấu trúc và kế hoạch | PM nghiệp vụ + tài chính | Phạm vi, mốc, WBS, định mức → lập ngân sách, lịch, nguồn lực → baseline được duyệt. | Kiểm tra mã chi phí, cấp phê duyệt và trách nhiệm ngân sách. |
| 3. Bố trí nguồn lực và vật tư | PM + HR + mua sắm/kho | Nhu cầu nhân công/vật tư → phân công, đặt hàng, cấp phát → lịch và cam kết nguồn lực. | Kiểm tra năng lực người, tồn kho, quyền mua và xung đột phân công. |
| 4. Thực hiện và ghi nhận | Nhóm dự án | Công việc, phiếu công, xuất vật tư, dịch vụ thuê ngoài → số giờ, giá trị sử dụng và chứng từ. | Phê duyệt giờ công, chi phí đúng mã dự án; tránh ghi trùng giờ/chi phí. |
| 5. Kiểm soát tiến độ và chi phí | PM + tài chính | Phần việc hoàn thành, chi phí thực tế, cam kết và ước tính còn lại → dự báo. | Phân biệt tiến độ nghiệp vụ với tỷ lệ ngân sách đã dùng; xử lý phát sinh đúng thẩm quyền. |
| 6. Nghiệm thu mốc | Khách hàng/chủ đầu tư + PM | Biên bản, sản phẩm bàn giao → xác nhận mốc hoàn thành. | Người duyệt và chứng từ theo điều khoản hợp đồng. |
| 7. Thanh toán nếu áp dụng | Kinh doanh/kế toán | Mốc được nghiệm thu và điều kiện thanh toán → hóa đơn, công nợ, thanh toán. | Thuế, doanh thu và hạch toán theo chính sách và quy định áp dụng; không suy ra doanh thu từ việc lập hóa đơn. |
| 8. Đóng dự án | PM + tài chính | Chứng từ, công việc, tồn đọng → chốt chi phí, bàn giao, trạng thái hoàn thành. | Không bỏ qua chi phí còn treo, PO chưa đóng, nghĩa vụ bảo hành và hậu kiểm. |

### 3.2. Các nhánh cần khảo sát riêng

- **Dự án giá trọn gói:** chi phí thực tế không thay đổi giá hợp đồng; việc tăng giá hoặc công bổ sung phải có quyết định và điều kiện hợp đồng.
- **Dự án theo thời gian/vật tư (T&M):** bảng công, định mức tính phí và hóa đơn phải được kết nối, nhưng *giờ công dùng để trả lương* có thể khác *giờ công đủ điều kiện tính phí khách hàng*.
- **Dự án nội bộ:** có thể theo dõi chi phí và phân bổ nội bộ mà không có khách hàng bên ngoài hoặc quy trình thu tiền.
- **Dự án sử dụng vật tư:** cần liên kết kho, mua hàng, phiếu xuất trả và giá vốn theo chính sách; tránh xuất kho “ngoài ERP” làm sai báo cáo chi phí.
- **Dự án có phần mềm/nguồn lực ngoài:** cần phân biệt cam kết mua sắm, hàng/dịch vụ đã nhận, hóa đơn và chi phí đã ghi nhận; việc đã thanh toán không đồng nghĩa với hoàn thành.

Đặc biệt, kế toán dự án có thể đòi hỏi quy tắc ghi nhận doanh thu, chi phí, phân bổ hoặc vốn hóa riêng. Các quy tắc này phải do tài chính và các bên có thẩm quyền xác nhận theo chính sách áp dụng; nhóm triển khai không tự chọn phương pháp dựa trên khả năng cấu hình của phần mềm.

## 4. Quy trình dịch vụ: từ yêu cầu đến xử lý và đối soát

Quy trình dịch vụ có thể bắt đầu từ yêu cầu bảo hành, phiếu sửa chữa, bảo trì định kỳ, khiếu nại hoặc hợp đồng dịch vụ. Một yêu cầu **miễn phí trong bảo hành** và một yêu cầu **có tính phí** có thể dùng các bước kỹ thuật giống nhau, nhưng khác về phê duyệt, vật tư, hóa đơn và chi phí.

### 4.1. Luồng Service-to-Resolution / Service-to-Cash

| Bước | Đầu vào và xử lý | Kết quả và chủ xác nhận |
|---|---|---|
| 1. Tiếp nhận | Khách hàng/đơn vị nội bộ báo sự cố; ghi loại tài sản, mức ưu tiên, thời điểm và kênh tiếp nhận. | Phiếu có mã duy nhất; đầu mối dịch vụ kiểm tra thông tin bắt buộc. |
| 2. Kiểm tra quyền lợi | Xác định hợp đồng, bảo hành, điều kiện dịch vụ hoặc báo giá. | Trạng thái miễn phí, thuộc hợp đồng hay có tính phí; người có thẩm quyền phê duyệt ngoại lệ. |
| 3. Điều phối | Gán nhóm kỹ thuật, năng lực, lịch, vật tư và địa điểm. | Lệnh dịch vụ/phiếu công với lịch và người chịu trách nhiệm. |
| 4. Thực hiện | Ghi công việc, giờ công, vật tư thay thế, kết quả kiểm tra và ảnh/chứng từ phù hợp. | Nhật ký thực hiện được người thực hiện và chủ nhiệm dịch vụ kiểm tra. |
| 5. Xác nhận hoàn thành | Khách hàng hoặc chủ yêu cầu đánh giá kết quả; xử lý nhánh chưa đạt nếu cần. | Phiếu được chấp nhận hoặc mở lại kèm lý do; không tự đóng chỉ vì kỹ thuật viên cập nhật trạng thái. |
| 6. Quyết toán nghiệp vụ | Tập hợp chi phí công, vật tư, nghĩa vụ bảo hành và căn cứ tính phí. | Hóa đơn/công nợ nếu có; tài chính và dịch vụ kiểm tra điều kiện ghi nhận. |
| 7. Đóng và phân tích | Đóng yêu cầu sau khi đủ điều kiện, cập nhật hồ sơ thiết bị/hợp đồng, báo cáo SLA và lỗi lặp. | Kết quả truy vết được và chỉ số phản hồi/chất lượng theo định nghĩa đã thống nhất. |

### 4.2. Các nhánh dễ bị bỏ sót

1. **Bảo hành so với tính phí:** hợp đồng hợp lệ nhưng loại lỗi không thuộc điều kiện bảo hành có thể yêu cầu báo giá và phê duyệt trước khi sửa. Vật tư đã xuất cho bảo hành vẫn có chi phí dù không phát hành hóa đơn cho khách.
2. **Không đủ phụ tùng:** phiếu chuyển sang chờ vật tư, liên kết mua hàng/tồn kho và cập nhật thời hạn; nếu hẹn lại với khách phải giữ lịch sử.
3. **Khắc phục không thành công:** mở lại/đổi kỹ thuật viên, theo dõi lần sửa và nguyên nhân; không cộng trùng thời gian hoặc vật tư khi chạy lại các giao dịch.
4. **Hợp đồng dịch vụ định kỳ:** có lịch bảo trì lặp, thời hạn hiệu lực, giới hạn số lần hoặc vật tư bao gồm; cần phân biệt phát sinh công việc và nghĩa vụ lập hóa đơn định kỳ.
5. **Dịch vụ do nhà thầu phụ thực hiện:** xác định ai phê duyệt kết quả, ai ghi chi phí và ai chịu trách nhiệm với khách hàng; đồng bộ hóa chứng từ giữa dịch vụ, mua sắm và kế toán.

**SLA (Service Level Agreement)** có thể quy định thời gian phản hồi, thời gian khôi phục hoặc thời gian giải quyết; cần mô tả cách bắt đầu/dừng đồng hồ, lịch làm việc, điều kiện tạm dừng và ngoại lệ. Không dùng một số “thời gian xử lý” không có định nghĩa để nghiệm thu báo cáo SLA.

## 5. Quy trình nhân sự: Hire-to-Retire theo phạm vi đã chọn

Nhân sự thường có dữ liệu liên quan đến nhiều phân hệ ERP: người phê duyệt, đơn vị tổ chức, trung tâm chi phí, nguồn lực dự án, bảng công, công nợ tạm ứng, quyền truy cập và dữ liệu lương. **Đưa nhân sự vào phạm vi** không mặc nhiên đồng nghĩa triển khai toàn bộ tuyển dụng, chấm công, tính lương và quyết toán nghĩa vụ với cơ quan quản lý.

### 5.1. Tách các mức triển khai

| Mức phạm vi | Nội dung có thể bàn giao | Điểm giao bắt buộc phải xác định |
|---|---|---|
| **Chỉ danh mục nhân sự và tổ chức** | Mã nhân viên, phòng ban, cấp quản lý, trạng thái làm việc, trung tâm chi phí. | Hệ thống chủ dữ liệu HR, tần suất đồng bộ, phê duyệt thay đổi và quyền truy cập. |
| **Phân bổ và ghi nhận giờ công** | Lịch/định mức nguồn lực, bảng công theo mã dự án hoặc phiếu dịch vụ. | Ai xác nhận giờ, công dùng cho chi phí hay tính phí, giao diện kế toán dự án. |
| **Nghỉ phép/chấm công** | Đăng ký, duyệt, ghi nhận vắng mặt hoặc dữ liệu công. | Ca làm việc, lịch nghỉ, quy tắc tính công và hệ thống trả lương. |
| **Payroll trong phạm vi** | Đầu vào tính lương, xử lý lương, chứng từ kế toán và thanh toán theo thiết kế được duyệt. | Chính sách lương, thuế, bảo hiểm, kỳ khóa, bảo mật dữ liệu nhạy cảm và người ký duyệt. |
| **Vòng đời nhân viên rộng hơn** | Onboarding, điều chuyển, đánh giá, nghỉ việc và bàn giao theo phạm vi. | Kết nối hệ thống tuyển dụng/HR, danh tính, tài sản cấp phát và thu hồi quyền. |

Các mức này có thể kết hợp. Ví dụ, doanh nghiệp giữ payroll trong hệ thống hiện tại nhưng dùng ERP để theo dõi giờ công của kỹ sư. Khi đó cần thiết kế giao diện dữ liệu phù hợp và **không** hứa triển khai payroll trong ERP.

### 5.2. Luồng Hire-to-Retire ở mức khái quát

1. **Tạo nhu cầu và phê duyệt vị trí:** kiểm soát ngân sách nhân sự và người cho phép tuyển theo chính sách doanh nghiệp.
2. **Tiếp nhận nhân viên:** HR tạo định danh, thông tin hợp lệ, đơn vị, quản lý, ngày hiệu lực; IT cấp danh tính và quyền theo vai trò đã được duyệt.
3. **Duy trì vòng đời:** ghi điều chuyển, thay đổi trung tâm chi phí, thay đổi quản lý hoặc trạng thái công tác với dấu vết và ngày hiệu lực.
4. **Thời gian và phân bổ:** nhân viên khai báo công/giờ dự án; quản lý nghiệp vụ xác nhận; dữ liệu được chuyển đến hệ thống tính chi phí/tính phí theo quy tắc phù hợp.
5. **Lương và nghĩa vụ liên quan nếu trong phạm vi:** bộ phận HR/payroll xác nhận dữ liệu kỳ, công thức và đầu ra; tài chính kiểm soát hạch toán và thanh toán theo quyền được phê duyệt.
6. **Nghỉ việc và bàn giao:** HR ghi ngày nghỉ hiệu lực; IT thu hồi quyền, các nhóm nghiệp vụ chuyển việc chưa hoàn thành, xử lý tài sản và dữ liệu còn giữ theo chính sách.

Đối với các hồ sơ nhạy cảm như lương, dữ liệu định danh, thông tin sức khỏe hoặc hồ sơ cá nhân, quyền xem và sửa phải theo **nguyên tắc tối thiểu cần thiết**. Thiết kế quy trình không nên đưa dữ liệu lương chi tiết vào báo cáo dự án hoặc màn hình của PM khi mục tiêu nghiệp vụ chỉ cần chi phí phân bổ đã được phê duyệt.

## 6. Các giao điểm liên phòng ban quyết định tính xuyên suốt

Ba chuỗi trên có thể dùng chung dữ liệu và sinh chứng từ liên kết. Cần quan sát **giao điểm**, không chỉ quy trình bên trong từng phân hệ.

| Dòng dữ liệu hoặc sự kiện | Bên tạo/có thẩm quyền | Bên nhận và mục đích | Kiểm soát cần có |
|---|---|---|---|
| Mã nhân viên và trạng thái hiệu lực | HR/hệ thống nhân sự chủ | ERP nguồn lực dự án, dịch vụ, phê duyệt và phân quyền | Tránh mã trùng; điều chuyển/nghỉ việc có ngày hiệu lực; đồng bộ lỗi có cảnh báo. |
| Giờ công được duyệt | Người thực hiện + quản lý có thẩm quyền | Dự án, dịch vụ, tính phí hoặc kế toán chi phí | Không dùng cùng một giờ cho hai đối tượng chi phí; phân biệt giờ làm và giờ tính phí. |
| Yêu cầu/cấp phát vật tư | PM dự án hoặc kỹ thuật dịch vụ | Kho, mua sắm, kế toán | Kiểm soát tồn kho, số lượng, mã dự án/phiếu dịch vụ và giá trị. |
| Mốc dự án được xác nhận | PM nghiệp vụ/khách hàng | Kế toán bán hàng và công nợ | Đủ bằng chứng nghiệm thu và điều khoản thanh toán; tránh lập hóa đơn hai lần. |
| Phiếu dịch vụ hoàn thành | Chủ dịch vụ/khách hàng | Tài chính, kho, hợp đồng, bảo hành | Phân loại có phí/miễn phí, giá và điều kiện ghi nhận, xử lý vật tư. |
| Dữ liệu lương tổng hợp nếu có | Payroll/hệ thống nhân sự | Sổ cái hoặc kế toán chi phí | Đúng kỳ, tài khoản, trung tâm chi phí; ẩn dữ liệu cá nhân không cần thiết. |
| Trạng thái hợp đồng/khách hàng | Kinh doanh hoặc bộ phận hợp đồng | Dự án, dịch vụ, lập hóa đơn | Hiệu lực, loại dịch vụ, điều khoản thu tiền và giá áp dụng. |

Sơ đồ một số luồng liên kết:

~~~text
      HR: nhân viên, tổ chức, trạng thái
                      |
                      v
              Phân công & giờ công
                /             \
               v               v
       Dự án khách hàng    Phiếu dịch vụ
         |          |        |        |
         v          v        v        v
    Mua sắm/kho   Nghiệm thu  Vật tư  Xác nhận
         |          |        |        |
         +----+-----+--------+--------+
              |
              v
      Kế toán: chi phí, doanh thu,
      công nợ và báo cáo liên phòng ban
~~~

Ở quy trình thực tế, dự án và dịch vụ có thể phát sinh chứng từ tài chính riêng, và dữ liệu HR có thể chỉ được đồng bộ qua một giao diện. Sơ đồ nêu **quan hệ nghiệp vụ**, không khẳng định tất cả bước phải nằm trong cùng một phần mềm hoặc cùng lúc.

## 7. Đầu vào và cấu hình cần chuẩn hóa trong khảo sát fit-gap

Sau khi xác định phạm vi, không nên lập tức cấu hình theo thói quen của phòng ban riêng lẻ. Nhóm triển khai cần mô hình hóa **AS-IS** (hiện trạng), **TO-BE** (đích), chênh lệch và quyết định xử lý.

### 7.1. Hồ sơ quy trình chuẩn

Mỗi quy trình thuộc phạm vi nên có:

1. **Mã, phiên bản và chủ sở hữu** (process owner), các pháp nhân/đơn vị áp dụng.
2. **Điểm bắt đầu và kết thúc** cùng các điều kiện được coi là hoàn thành.
3. **Các bước và biến thể**: luồng thường, hủy, trả lại, sửa đổi, tạm dừng và ngoại lệ.
4. **Vai trò và quyết định**: người tạo, duyệt, thực hiện, soát xét, đóng; phân tách nhiệm vụ quan trọng.
5. **Dữ liệu và chứng từ**: nguồn gốc, quy tắc mã hóa, trường bắt buộc, luồng hạch toán và báo cáo.
6. **Hệ thống tham gia**: ERP, HR, CRM, kho, hệ thống dịch vụ, cổng khách hàng; phương thức và thời điểm đồng bộ.
7. **Kiểm soát**: phê duyệt, giới hạn giá trị, cảnh báo, đối soát, nhật ký, bảo mật và tình huống khôi phục.
8. **Tiêu chí nghiệm thu**: kịch bản SIT/UAT, kết quả mong đợi, báo cáo và người chấp nhận.

### 7.2. Fit-gap theo quyết định và tác động

| Phát hiện khi khảo sát | Phương án cần đánh giá | Tác động có thể phát sinh |
|---|---|---|
| Mỗi đội dự án dùng mã WBS khác nhau. | Chuẩn hóa cấu trúc hoặc xây quy tắc ánh xạ. | Báo cáo chi phí, migration và giao diện giờ công. |
| Phiếu dịch vụ được đóng ngay khi kỹ thuật viên báo xong. | Bổ sung xác nhận của khách/chủ dịch vụ trước khi khóa. | Workflow, SLA, xử lý tranh chấp, quyền đóng phiếu. |
| HR quản lý nhân viên tại một hệ thống riêng. | Giữ hệ thống chủ, đồng bộ thông tin tối thiểu cần thiết. | Mã dùng chung, ngày hiệu lực, giao diện và lỗi đồng bộ. |
| Giờ công làm dự án không có bước duyệt. | Thiết kế phê duyệt và khóa kỳ theo đơn vị. | Chi phí, tính phí, trách nhiệm người quản lý và đào tạo. |
| Dịch vụ bảo hành không xuất hóa đơn. | Ghi nhận chi phí vật tư/công, nhánh không tính phí. | Hạch toán, chính sách bảo hành và báo cáo chi phí dịch vụ. |

Mọi khác biệt phải có người quyết định, mức độ ưu tiên, tác động tới phạm vi, cấu hình/tùy chỉnh, dữ liệu, tích hợp, kiểm thử và chi phí/tiến độ. Nếu cần tính năng mới ngoài đường cơ sở, phải xử lý qua **change control** trước khi coi đó là cam kết bàn giao.

## 8. Thiết kế dữ liệu và tích hợp cho các quy trình có điều kiện

### 8.1. Danh mục dữ liệu cần xác định

| Quy trình | Dữ liệu nền | Dữ liệu giao dịch / số dư liên quan | Người xác nhận đúng đắn |
|---|---|---|---|
| Dự án | Mã dự án, WBS, khách hàng, hợp đồng, người quản lý, danh mục chi phí. | Ngân sách, PO, giờ công, chi phí, mốc nghiệm thu, công nợ, chi phí còn mở. | Chủ dự án nghiệp vụ, tài chính, quản lý ngân sách. |
| Dịch vụ | Khách hàng, thiết bị, hợp đồng/bảo hành, loại yêu cầu, SLA, danh mục công và vật tư. | Ticket, lệnh dịch vụ, giờ công, xuất kho, kết quả sửa, hóa đơn hoặc hoàn phí. | Chủ dịch vụ, kho, kinh doanh và tài chính theo miền. |
| Nhân sự | Mã nhân viên, tổ chức, quản lý, trạng thái, vị trí/trung tâm chi phí. | Bảng công, nghỉ phép, điều chuyển, dữ liệu payroll nếu thuộc phạm vi. | HR, quản lý trực tiếp, payroll và tài chính theo trách nhiệm. |

Khi chuyển đổi dữ liệu, phải xác định **hệ thống chủ (system of record)**, chính sách cấp mã, phiên bản thông tin, thời điểm hiệu lực, giới hạn lịch sử, tệp nguồn và phương thức đối soát. Một nhân viên đã nghỉ không được tự động xuất hiện là nguồn lực đang sẵn sàng do giao diện thiếu ngày hiệu lực.

### 8.2. Giao diện cần được đặc tả đầu-cuối

Mỗi giao diện phải nêu: sự kiện kích hoạt, nguồn/đích, trường dữ liệu, định dạng, định danh duy nhất, chu kỳ đồng bộ, giao thức, quyền truy cập, cơ chế xác nhận nhận dữ liệu, xử lý lỗi, chạy lại và đối soát. Với dữ liệu biến đổi thường xuyên, phải quyết định xử lý **thứ tự sự kiện** và cập nhật muộn.

Ví dụ, khi HR điều chuyển nhân viên từ trung tâm chi phí A sang B từ ngày 01/07, không mặc định toàn bộ giờ công trước ngày hiệu lực phải bị phân bổ lại. Hệ thống cần có quy tắc ghi nhận theo **ngày phát sinh** hay **ngày hạch toán** được chủ quy trình duyệt. Nếu cùng một bản ghi giờ công được gửi lại, giao diện phải xử lý theo khóa dữ liệu và quy tắc cập nhật để không tính chi phí hai lần.

### 8.3. Phân quyền và phân tách nhiệm vụ

- **Dự án:** người lập chi phí hoặc bảng công không nhất thiết có quyền tự duyệt; quyền sửa ngân sách và quyền chấp nhận mốc nghiệm thu phải giới hạn.
- **Dịch vụ:** người sửa phiếu không mặc nhiên được miễn phí dịch vụ, điều chỉnh giá hay phát hành hóa đơn; mọi ngoại lệ quan trọng cần dấu vết.
- **Nhân sự:** HR được sửa hồ sơ theo vai trò; PM chỉ xem dữ liệu nguồn lực cần thiết; bảng lương, định danh cá nhân và thông tin nhạy cảm bị hạn chế theo chức trách.
- **Tích hợp:** tài khoản hệ thống có quyền tối thiểu, có người sở hữu, log và phương án thu hồi; không dùng tài khoản quản trị cá nhân để thực thi giao diện thường kỳ.

Quyền thực tế phải được thiết kế theo chính sách doanh nghiệp, yêu cầu pháp luật áp dụng và nguyên tắc phân tách nhiệm vụ (Segregation of Duties – SoD). Kiểm thử chỉ với tài khoản quản trị sẽ không chứng minh người dùng cuối thực hiện đúng quyền của mình.

## 9. Kiểm thử xuyên suốt: từ tình huống đến bằng chứng

Kiểm thử đơn chức năng (unit/module) trả lời một thao tác có chạy đúng không; **System Integration Testing (SIT)** kiểm tra tương tác giữa phân hệ/hệ thống; **User Acceptance Testing (UAT)** chứng minh nghiệp vụ và kiểm soát phù hợp với nhu cầu đã được phê duyệt.

### 9.1. Bộ kịch bản tối thiểu theo nhánh

| Mã | Tình huống kiểm thử liên phòng ban | Kết quả cần đối chiếu |
|---|---|---|
| PRJ-01 | Tạo dự án khách hàng → duyệt ngân sách → phân công → ghi công/vật tư → xác nhận mốc → tạo căn cứ hóa đơn. | Mã dự án đúng, chi phí vào WBS, không trùng giờ công, hóa đơn đúng mốc và điều khoản. |
| PRJ-02 | Chi phí dự án vượt ngưỡng hoặc mốc nghiệm thu bị từ chối. | Có kiểm soát phê duyệt/ngoại lệ; không tự lập hóa đơn khi chưa đủ điều kiện. |
| SRV-01 | Nhận phiếu bảo hành → cấp vật tư → sửa chữa → khách xác nhận → đóng phiếu không tính phí. | Tồn kho và chi phí dịch vụ được cập nhật; không có hóa đơn sai. |
| SRV-02 | Phiếu ngoài bảo hành → duyệt báo giá → thực hiện → lập hóa đơn → công nợ. | Mức giá, thuế, vật tư và công nợ đúng; xử lý không được chấp nhận có đường quay lại. |
| HR-01 | HR tạo nhân viên → đồng bộ → phân công dự án → gửi/duyệt bảng công. | Mã, đơn vị, quyền truy cập, ngày hiệu lực và chi phí phân bổ nhất quán. |
| HR-02 | Nhân viên điều chuyển/nghỉ việc giữa kỳ. | Lịch sử được giữ, giờ công đúng kỳ, phân quyền được cập nhật/thu hồi, giao diện xử lý sự kiện muộn. |
| INT-01 | Giao diện thất bại, gửi lại bản ghi hoặc mất kết nối. | Có cảnh báo và log, chạy lại không nhân đôi giao dịch, hai hệ thống đối soát được. |

Mã trên là **mã ví dụ**; lựa chọn trường hợp thực tế chỉ theo phạm vi đã duyệt. Nếu payroll không thuộc phạm vi, UAT chỉ xác nhận giao diện/kết quả tích hợp được cam kết, không tự bổ sung kỳ kiểm thử tính lương trong ERP.

### 9.2. Cấu trúc một test case có thể nghiệm thu

Một kịch bản đầy đủ cần có:

- **Tiền điều kiện:** bản cấu hình, dữ liệu thử, trạng thái hợp đồng/dự án/nhân viên, phân quyền và giao diện.
- **Các bước thực hiện:** ai thao tác ở hệ thống nào, theo thứ tự nào, dữ liệu nhập và nhánh quyết định.
- **Kết quả kỳ vọng:** trạng thái, giá trị tài chính, chứng từ, dữ liệu giao tiếp, phân quyền, log và báo cáo.
- **Đối soát:** tổng nguồn–đích, số bản ghi, số giờ công/chi phí, tài khoản, công nợ và ngoại lệ theo quy tắc đã duyệt.
- **Bằng chứng:** ID chứng từ, kết quả so sánh, log, ảnh màn hình phù hợp, người thực hiện và ngày thử.
- **Chấp nhận:** người duyệt UAT, mức độ lỗi chặn, cách sửa và vòng kiểm thử lại.

Không dùng số “đã qua 95% test” để tự kết luận có thể go-live nếu 5% còn lại gồm lỗi chặn lập hóa đơn, dữ liệu lương, phân quyền hoặc sai lệch kế toán. Ngưỡng và tiêu chí phải được quy định theo rủi ro của quy trình.

## 10. Chuyển đổi, go-live và bàn giao vận hành

### 10.1. Điều kiện sẵn sàng

Khi quy trình dự án, dịch vụ hay nhân sự nằm trong phạm vi, kế hoạch cutover phải bao gồm **chuyển cả dữ liệu lẫn quyền xử lý công việc đang mở**.

| Nhóm | Ví dụ dữ liệu/công việc đang mở | Câu hỏi tại cutover |
|---|---|---|
| Dự án | Dự án chưa nghiệm thu, WBS, PO còn mở, bảng công chưa duyệt, hợp đồng còn công nợ. | Chuyển số dư/chi phí tới ngày nào; xử lý bảng công chưa khóa; tránh lặp chứng từ ở hai hệ thống thế nào? |
| Dịch vụ | Ticket đang chờ vật tư, bảo hành chưa hết hạn, lịch bảo trì, lệnh công chưa hoàn tất. | Ticket nào tiếp tục ở hệ thống cũ, ticket nào sang ERP; khách hàng tra cứu ở đâu? |
| Nhân sự | Hồ sơ hiệu lực, thay đổi tổ chức, ngày nghỉ việc, kỳ công đang mở, tài khoản phải cấp/thu hồi. | Sự kiện phát sinh trong khoảng đóng băng xử lý thế nào; ai duyệt công và quyền trong ngày chuyển đổi? |

Cần có **ngày chốt nguồn**, kế hoạch nhập số dư, người kiểm tra tổng đối soát, lịch xử lý giao dịch phát sinh giữa hai lần trích xuất, cơ chế thông báo tới người dùng và ngưỡng quyết định **go/no-go**. Tùy cách vận hành, kế hoạch quay lui có thể cần đồng bộ cả chứng từ tài chính, phiếu dịch vụ và dữ liệu giờ công để tránh hai nguồn tạo giao dịch song song.

### 10.2. Kiểm soát trong hypercare và bàn giao

Trong giai đoạn hỗ trợ tăng cường sau go-live, theo dõi các tình huống thực tế:

- Phiếu dịch vụ chờ, trễ SLA, lỗi đặt lịch hoặc thiếu vật tư.
- Giờ công không lên dự án, nhầm trung tâm chi phí hoặc vượt số lần gửi.
- Hóa đơn phát sinh sai căn cứ hợp đồng/mốc dịch vụ; chênh lệch tồn kho, công nợ hoặc báo cáo.
- Nhân viên nghỉ việc còn truy cập được hoặc nhân viên mới không nhận được quyền tối thiểu.
- Giao diện bị nghẽn, dữ liệu gửi trùng, mapping sai hoặc không có chủ xử lý.

Từng sự cố cần một mã, mức nghiêm trọng, chủ trách nhiệm, phương án khắc phục, thời gian xử lý và bằng chứng đóng. Khi bàn giao, đội vận hành cần nhận **sơ đồ quy trình đã duyệt, hướng dẫn thao tác, danh mục tích hợp, vai trò/quyền, runbook xử lý lỗi, báo cáo đối soát, danh sách tồn đọng và người phụ trách**.

## 11. Tình huống minh họa: công ty kỹ thuật triển khai ba luồng liên kết

**Bối cảnh giả định để học tập:** Công ty Kỹ thuật Minh An triển khai ERP đợt 1 cho một pháp nhân. Doanh nghiệp bán dự án lắp đặt thiết bị và cung cấp bảo trì sau bán. **Trong phạm vi** có quản lý dự án khách hàng, phiếu dịch vụ, xuất vật tư, giờ công và hạch toán liên quan. **Ngoài phạm vi** là tuyển dụng và tính lương; hệ thống HR hiện hữu vẫn là nguồn quản lý nhân viên. ERP nhận mã nhân viên, trung tâm chi phí và trạng thái hiệu lực theo giao diện được phê duyệt.

### 11.1. Dữ kiện của một chu kỳ

| Sự kiện | Dữ kiện minh họa | Tác động cần kiểm tra |
|---|---|---|
| Dự án lắp đặt P-01 | Hợp đồng giá **300 triệu đồng**, chưa xét VAT; hai mốc nghiệm thu, mỗi mốc là cơ sở thanh toán **150 triệu** theo điều khoản minh họa. | Mã dự án, mốc nghiệm thu, điều kiện lập hóa đơn và tình trạng công nợ. |
| Vật tư cấp cho P-01 | Đã xuất đúng **30 triệu đồng** giá trị vật tư theo chính sách định giá trong ví dụ. | Giảm tồn kho, chi phí/vị trí ghi nhận theo cấu hình được duyệt, chứng từ gắn P-01. |
| Nhân công dự án P-01 | Hai kỹ sư khai tổng cộng **40 giờ** được duyệt, đơn giá chi phí quản trị **250.000 đồng/giờ**. | Chi phí phân bổ cho dự án là **10 triệu đồng**, không được tính lại ở phiếu dịch vụ. |
| Nghiệm thu | Khách hàng xác nhận **mốc 1**, mốc 2 chưa nghiệm thu. | Chỉ tạo căn cứ lập hóa đơn mốc 1 theo điều khoản được duyệt; không tự coi toàn bộ 300 triệu đã đủ điều kiện lập hóa đơn. |
| Phiếu bảo hành S-01 | Khách báo lỗi trong thời hạn bảo hành; kỹ thuật xử lý **2 giờ**, không dùng vật tư và không phát hành hóa đơn. | Ghi nhận phiếu, chi phí công theo chính sách, xác nhận sửa xong và không tạo doanh thu dịch vụ tính phí. |
| Dữ liệu HR | Một kỹ sư có ngày nghỉ việc hiệu lực sau kỳ công. | 40 giờ đã duyệt trước ngày hiệu lực được lưu lịch sử; quyền tương lai cần bị thu hồi đúng mốc. |

Trong ví dụ, nếu **40 giờ P-01** không bao gồm **2 giờ S-01**, tổng thời gian có nghiệp vụ được nêu là **42 giờ**. Nếu hệ thống gửi lại bảng công P-01 qua giao diện, phải dựa vào ID dòng công để tránh thêm 40 giờ lần nữa.

Chi phí công được duyệt của P-01:

\[
40\text{ giờ}\times250.000\text{ đồng/giờ}=10.000.000\text{ đồng}
\]

Tổng hai nhóm chi phí trực tiếp minh họa đã tập hợp cho P-01 là:

\[
30.000.000+10.000.000=40.000.000\text{ đồng}
\]

Đây chỉ là **hai thành phần chi phí được nêu**, chưa phải tổng chi phí đầy đủ hoặc giá vốn đã ghi nhận của dự án; chưa có dữ liệu về chi phí nhà thầu phụ, phân bổ chung, nghĩa vụ bảo hành và quy tắc ghi nhận kế toán. Tương tự, nghiệm thu mốc 1 tạo cơ sở lập hóa đơn **150 triệu đồng theo giả định hợp đồng**, không cho phép kết luận doanh thu kế toán hoặc tiền đã thu khi thiếu dữ kiện và chính sách liên quan.

### 11.2. Ba quyết định cần đi qua vai trò đúng

1. **Mốc 1 chưa có biên bản khách hàng ký:** PM nghiệp vụ không thể tự đẩy mốc sang trạng thái đủ điều kiện lập hóa đơn nếu hợp đồng yêu cầu biên bản; tài chính giữ trạng thái chờ.
2. **S-01 là bảo hành:** chủ dịch vụ kiểm tra hợp đồng, điều phối và xác nhận kết quả; kho/tài chính ghi chi phí nếu có. Phiếu được đóng theo tiêu chí được duyệt và **không** tạo hóa đơn tính phí.
3. **Nhân viên nghỉ việc sau kỳ công:** HR phát sự kiện có ngày hiệu lực, hệ thống phân quyền thu hồi quyền đúng hạn; PM vẫn xem được lịch sử giờ công hợp lệ của dự án theo quyền nghiệp vụ, không cần xem hồ sơ lương cá nhân.

### 11.3. Bài học thực hành từ ví dụ

Một bài kiểm thử đạt phải chứng minh **cùng mã nhân viên, mã dự án, mã phiếu dịch vụ và chứng từ** liên kết được xuyên các bộ phận theo đúng quyền. Những phép kiểm chỉ chạy được chức năng tạo dự án, tạo ticket hay tạo nhân viên riêng lẻ không phát hiện lỗi đếm trùng giờ công, sai thời điểm hiệu lực, lập hóa đơn khi chưa có nghiệm thu hoặc tính phí nhầm bảo hành.

## 12. Sai sót thường gặp

| Sai sót | Hậu quả | Cách xử lý |
|---|---|---|
| Tự đưa tất cả tính năng dự án, dịch vụ, HR vào đợt 1 vì ERP có phân hệ đó. | Phình phạm vi, tăng chi phí, khó nghiệm thu. | Chỉ triển khai chuỗi có nhu cầu, chủ sở hữu, đầu ra và baseline được duyệt. |
| Chỉ vẽ luồng của một phòng ban. | Mất điểm giao kho, kế toán, HR hoặc hệ thống khác. | Đi từ trigger đến kết quả, xác định mọi vai trò/chứng từ liên quan. |
| Nhầm PM triển khai ERP với PM quản lý dự án khách hàng trong ERP. | Giao sai vai trò, sai WBS và tiêu chí nghiệm thu. | Ghi rõ đối tượng dự án và phạm vi kinh doanh. |
| Dùng giờ công HR làm đồng thời giờ tính phí mà không có quy tắc. | Sai doanh thu, chi phí hoặc tranh chấp khách hàng. | Quy định nguồn và điều kiện duyệt riêng cho giờ trả lương, giờ tính phí, giờ phân bổ. |
| Đóng phiếu dịch vụ khi chưa có xác nhận hoặc bỏ qua nhánh bảo hành. | Sai SLA, sai phí và tồn đọng khách hàng. | Kiểm tra điều kiện đóng, nhánh bảo hành/tính phí và quyền ngoại lệ. |
| Dữ liệu nhân viên không có ngày hiệu lực. | Phân công cho người đã nghỉ, sai trung tâm chi phí hoặc quyền truy cập. | Đồng bộ biến động với ngày hiệu lực và đối soát. |
| Chỉ chạy kiểm thử màn hình và API riêng lẻ. | Sai chứng từ xuyên phân hệ chỉ phát hiện sau go-live. | SIT/UAT đầu-cuối gồm hạch toán, báo cáo, quyền và ngoại lệ. |
| Nạp danh mục nhưng bỏ qua dự án, ticket và bảng công đang mở. | Không thể tiếp tục quy trình sau chuyển đổi. | Chốt open items và phương án tiếp nhận trách nhiệm tại cutover. |
| Tính % ngân sách đã chi như % dự án hoàn thành. | Sai tiến độ thực hiện và điều kiện nghiệm thu. | Đo mốc/deliverable được xác nhận; theo dõi chi phí là chỉ tiêu riêng. |

## 13. Checklist nghiệm thu phạm vi quy trình xuyên suốt

Trước khi ký thiết kế hoặc chấp nhận UAT/go-live, nhóm dự án kiểm tra:

- [ ] Đã xác định rõ quy trình dự án, dịch vụ, nhân sự nào **trong**, **ngoài** hoặc **chưa quyết định** cho từng đơn vị và giai đoạn.
- [ ] Mỗi quy trình có điểm bắt đầu, kết thúc, chủ sở hữu, vai trò, bước chính, nhánh ngoại lệ và tiêu chí hoàn thành.
- [ ] Đã chốt hệ thống nguồn/đích, mã định danh, chủ dữ liệu, phương thức giao diện và quy tắc chạy lại/đối soát.
- [ ] Các giao điểm với kho, mua sắm, kế toán, bán hàng, HR, hợp đồng và phân quyền đều có trách nhiệm rõ.
- [ ] Quy trình dự án kiểm soát ngân sách, giờ công/vật tư, mốc nghiệm thu và căn cứ tính phí theo phạm vi.
- [ ] Quy trình dịch vụ phân biệt bảo hành/có phí, SLA, vật tư, xác nhận hoàn thành và cách đóng phiếu.
- [ ] Quy trình nhân sự nêu mức phạm vi thực tế, ngày hiệu lực, quyền xem dữ liệu, dữ liệu chi phí và hệ thống payroll nếu có.
- [ ] Các quyết định fit-gap và thay đổi phạm vi đã có phê duyệt, phiên bản, tác động và kiểm soát liên quan.
- [ ] SIT/UAT kiểm tra cả luồng chuẩn và lỗi, hủy, gửi lại, thay đổi/điều chuyển, đồng bộ trễ, sai quyền hoặc sai chứng từ.
- [ ] Kế hoạch migration/cutover có tập dữ liệu đang mở, mốc đóng băng, đối soát, xử lý giao dịch chuyển tiếp và chủ ký sign-off.
- [ ] Kế hoạch hypercare và bàn giao xác định cách giám sát lỗi, người tiếp nhận, tài liệu vận hành và các tồn đọng có chủ.

**Điểm cần ghi nhớ:** quy trình dự án, dịch vụ và nhân sự chỉ có ý nghĩa trong triển khai ERP khi **phù hợp phạm vi nghiệp vụ đã phê duyệt** và vận hành được từ sự kiện mở đầu đến kết quả cuối cùng. Cách triển khai đúng là xác định điểm giao giữa các bộ phận, dữ liệu và quyền quyết định, sau đó chứng minh chuỗi đó bằng kiểm thử, đối soát, nghiệm thu và hồ sơ bàn giao — kể cả khi một phần quy trình nằm ở hệ thống ngoài ERP.
