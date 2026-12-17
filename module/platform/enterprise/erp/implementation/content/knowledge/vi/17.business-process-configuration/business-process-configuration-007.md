# Tham số thuế hoặc yêu cầu địa phương dựa trên quy định đã được kiểm chứng

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt quy định pháp lý, hướng dẫn có thẩm quyền, chính sách nội bộ, dữ liệu chủ và tham số cấu hình ERP.
2. Xác minh nguồn quy định theo đúng quốc gia, địa phương, pháp nhân, loại giao dịch và ngày hiệu lực trước khi chuyển thành cấu hình.
3. Lập sổ đăng ký yêu cầu thuế/bản địa hóa có trích dẫn điều khoản, phạm vi áp dụng, cách diễn giải, người phê duyệt và lịch sử cập nhật.
4. Chuyển quy định đã được xác nhận thành quy tắc xác định thuế, mã thuế, tài khoản, biểu mẫu, báo cáo, hóa đơn điện tử và điều kiện xử lý.
5. Quản lý sự khác nhau giữa các pháp nhân, chi nhánh và địa điểm hoạt động mà không áp dụng nhầm tham số giữa các đơn vị.
6. Thiết kế kiểm thử biên, kiểm thử ngày hiệu lực, kiểm thử làm tròn, kiểm thử tích hợp và đối soát sổ cái/báo cáo thuế.
7. Quản lý thay đổi khi quy định được sửa đổi, bao gồm đánh giá ảnh hưởng, cấu hình, migration, cutover, nghiệm thu và bàn giao vận hành.

## 1. Mục đích và phạm vi

Trong triển khai ERP, tham số thuế và yêu cầu địa phương ảnh hưởng trực tiếp đến cách hệ thống ghi nhận giao dịch, tính tiền thuế, tạo hóa đơn, hạch toán, báo cáo và cung cấp bằng chứng tuân thủ. Một cấu hình sai có thể khiến nhiều giao dịch sai cùng lúc, lan qua các pháp nhân, kỳ kế toán và hệ thống tích hợp.

Chủ đề này thuộc module **ERP_IMPLEMENTATION**: từ khảo sát quy trình và fit-gap đến cấu hình, phân quyền, tích hợp, migration, kiểm thử liên phòng ban, cutover, nghiệm thu và hỗ trợ vận hành. Bài học tập trung vào cách chuyển **quy định đã được kiểm chứng** thành tham số ERP có thể quản lý và kiểm thử.

Phạm vi có thể bao gồm:

- Thuế gián thu, thuế đầu vào/đầu ra, thuế tiêu thụ hoặc các sắc thuế áp dụng cho hàng hóa/dịch vụ.
- Thuế khấu trừ tại nguồn, khoản giữ lại và nghĩa vụ kê khai liên quan.
- Quy tắc hóa đơn điện tử, mã loại hóa đơn, nội dung bắt buộc và thời điểm lập.
- Thuế nhập khẩu, xuất khẩu hoặc quy tắc hải quan khi thuộc phạm vi ERP.
- Quy tắc địa phương về đăng ký pháp nhân, chi nhánh, địa chỉ, mã số định danh, tiền tệ và báo cáo.
- Lịch tài chính, kỳ báo cáo, ngôn ngữ, định dạng ngày/số và các yêu cầu vận hành có căn cứ.
- Tích hợp với cổng hóa đơn, ngân hàng, hải quan, cơ quan quản lý hoặc hệ thống kê khai.

Không phải mọi yêu cầu địa phương đều là quy định thuế. Một số là quy định pháp luật, một số là điều kiện kỹ thuật của cổng chính thức, một số là chính sách nội bộ hoặc lựa chọn trình bày. Phải phân loại đúng trước khi cấu hình.

Bài này trình bày phương pháp quản trị và ví dụ giả định. Các mức thuế, mã, ngày và số liệu minh họa **không phải mức thuế hiện hành hoặc kết luận pháp lý cho bất kỳ giao dịch thật nào**. Việc xác định nghĩa vụ thực tế phải do chuyên gia thuế/pháp chế có thẩm quyền xác nhận dựa trên văn bản áp dụng tại thời điểm giao dịch.

## 2. Phân biệt quy định, diễn giải, chính sách và tham số ERP

Một lỗi phổ biến là nhận được yêu cầu “thêm mã thuế 8%” rồi cấu hình ngay. Con số đó có thể là mức giả định cho một loại giao dịch, mức theo giai đoạn, mức dành cho nhóm hàng đủ điều kiện, hoặc chỉ là một ví dụ trong email. ERP không thể tự xác định ý nghĩa pháp lý từ một con số.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Quy định pháp lý** | Văn bản có hiệu lực đặt ra nghĩa vụ hoặc điều kiện | Điều khoản quy định cách xác định thuế suất và thời điểm tính thuế |
| **Hướng dẫn có thẩm quyền** | Văn bản/công bố chính thức giúp giải thích hoặc thực hiện quy định trong phạm vi có giá trị áp dụng | Hướng dẫn của cơ quan có thẩm quyền về hồ sơ, biểu mẫu hoặc cách nộp |
| **Diễn giải chuyên môn đã duyệt** | Kết luận của chuyên gia thuế/pháp chế về cách áp dụng vào giao dịch cụ thể | Kết luận nhóm dịch vụ thuộc trường hợp nào sau khi rà soát hồ sơ |
| **Chính sách nội bộ** | Quy tắc doanh nghiệp lựa chọn trong phạm vi pháp luật cho phép | Cấp phê duyệt nội bộ cho khoản chi |
| **Dữ liệu chủ** | Thông tin về pháp nhân, địa điểm, đối tác, hàng hóa/dịch vụ | Mã số thuế, địa chỉ đăng ký, nhóm sản phẩm |
| **Tham số cấu hình** | Giá trị và điều kiện ERP dùng để thực thi quy tắc đã được duyệt | Tax code, rate, tax account, effective date |
| **Quy trình vận hành** | Cách người dùng thực hiện, rà soát và xử lý ngoại lệ | Ai xác nhận mã hàng đủ điều kiện áp dụng chính sách |

Quy định không tự động trở thành một trường cấu hình duy nhất. Có thể cần kết hợp điều kiện giao dịch, master data, bảng hiệu lực, workflow, mẫu hóa đơn, tài khoản kế toán và báo cáo.

### Ví dụ về cách phân biệt

Giả sử chuyên gia thuế xác nhận một nhóm giao dịch giả định được áp dụng một mức thuế cụ thể trong một khoảng thời gian. ERP có thể cần:

- Một tax code riêng cho nhóm giao dịch.
- Điều kiện xác định theo pháp nhân, loại hàng/dịch vụ và ngày tính thuế.
- Tài khoản thuế đầu ra hoặc đầu vào phù hợp.
- Mapping sang mã trên hóa đơn điện tử.
- Quy tắc hiển thị căn cứ/diễn giải nếu yêu cầu.
- Báo cáo kê khai và đối soát tương ứng.
- Ngày bắt đầu, ngày kết thúc và xử lý giao dịch điều chỉnh.

Chỉ nhập một tỷ lệ vào danh mục thuế sẽ không đủ nếu điều kiện áp dụng còn phụ thuộc loại hàng, nơi cung cấp, tư cách người mua hoặc thời điểm giao dịch.

## 3. Nguyên tắc xác minh nguồn quy định

Trước khi tạo hoặc sửa tham số, nhóm dự án phải chứng minh nguồn thông tin đủ tin cậy, còn hiệu lực và áp dụng đúng phạm vi.

### Thứ tự nguồn cần xem xét

1. **Văn bản pháp luật chính thức** được ban hành và công bố theo hệ thống pháp luật có thẩm quyền.
2. **Văn bản sửa đổi, bổ sung, thay thế hoặc quy định chuyển tiếp** liên quan đến văn bản gốc.
3. **Hướng dẫn/chỉ dẫn chính thức** của cơ quan có thẩm quyền, trong phạm vi và giá trị pháp lý của loại tài liệu đó.
4. **Ý kiến chuyên môn được phê duyệt** của bộ phận thuế/pháp chế hoặc cố vấn được doanh nghiệp ủy quyền, gắn với hồ sơ và giả định cụ thể.
5. **Đặc tả kỹ thuật chính thức** của cổng hóa đơn, kê khai, hải quan hoặc giao diện nhà nước, khi cần xác định cấu trúc trao đổi.
6. Tài liệu của nhà cung cấp ERP, tư vấn, hiệp hội hoặc bài viết chuyên môn chỉ dùng để tham khảo và tìm đầu mối; không tự thay thế căn cứ pháp lý.

Đối với triển khai tại Việt Nam, nhóm phụ trách cần đối chiếu văn bản chính thức và hướng dẫn từ cơ quan có thẩm quyền tại Việt Nam, đồng thời kiểm tra tình trạng sửa đổi, thay thế và thời điểm hiệu lực. Không lấy bài viết quảng bá của nhà cung cấp hoặc một bản tóm tắt trên mạng làm căn cứ duy nhất.

### Những thông tin phải xác minh trên nguồn

- Cơ quan ban hành và loại văn bản.
- Số/ký hiệu, ngày ban hành, ngày công bố nếu khác.
- Điều, khoản, điểm hoặc phụ lục làm căn cứ.
- Ngày có hiệu lực và ngày hết hiệu lực nếu có.
- Văn bản sửa đổi, thay thế, đình chỉ hoặc quy định chuyển tiếp.
- Đối tượng, ngành, địa bàn, pháp nhân và loại giao dịch thuộc phạm vi.
- Điều kiện, ngoại lệ, ngưỡng và hồ sơ chứng minh.
- Cách xử lý giao dịch phát sinh trước/sau ngày thay đổi.
- Tình trạng nguồn tại ngày chuyên gia xác minh.

**Ngày ban hành không đồng nghĩa ngày hiệu lực.** Một văn bản có thể được ban hành hôm nay nhưng chỉ có hiệu lực sau một khoảng thời gian, hoặc có quy định chuyển tiếp cho hợp đồng/giao dịch đã phát sinh. ERP phải dùng ngày áp dụng đúng theo quy tắc đã được xác nhận.

## 4. Sổ đăng ký căn cứ pháp lý và yêu cầu địa phương

Nên có một sổ đăng ký riêng, liên kết tới requirement, gap, quyết định cấu hình, test và release. Mỗi yêu cầu phải truy được về nguồn và người xác nhận.

| Trường | Nội dung cần lưu |
|---|---|
| Legal requirement ID | Mã ổn định, ví dụ TAX-VN-014 |
| Jurisdiction | Quốc gia, tỉnh/thành, khu vực hoặc cơ quan quản lý |
| Legal entity/branch | Pháp nhân, chi nhánh hoặc cơ sở áp dụng |
| Topic | Thuế suất, thời điểm tính thuế, hóa đơn, khấu trừ, báo cáo |
| Source type | Luật, nghị định, thông tư, hướng dẫn, đặc tả chính thức, ý kiến chuyên môn |
| Source reference | Số/ký hiệu, điều khoản, đường dẫn kho tài liệu chính thức |
| Issued/effective date | Ngày ban hành và ngày hiệu lực |
| Amendment status | Văn bản sửa đổi/thay thế và tình trạng hiệu lực |
| Applicability | Loại giao dịch, hàng hóa/dịch vụ, đối tượng và điều kiện |
| Interpretation | Cách áp dụng đã được chuyên gia xác nhận |
| Evidence | Hồ sơ, quyết định, ý kiến và tài liệu hỗ trợ |
| Business owner | Chủ quy trình hoặc chủ nghiệp vụ |
| Tax/legal approver | Người có thẩm quyền xác nhận cách áp dụng |
| ERP mapping | Tax code, rule, account, form, report, interface |
| Test references | SIT/UAT và kết quả kiểm chứng |
| Version/status | Phiên bản, ngày rà soát, trạng thái hiện hành |

### Trạng thái của yêu cầu pháp lý

| Trạng thái | Ý nghĩa |
|---|---|
| DISCOVERED | Mới phát hiện, chưa xác minh |
| SOURCE_COLLECTED | Đã thu thập nguồn nhưng chưa kết luận áp dụng |
| UNDER_REVIEW | Đang được chuyên gia thuế/pháp chế rà soát |
| INTERPRETATION_APPROVED | Cách áp dụng đã được người có thẩm quyền xác nhận |
| CONFIGURED | Đã cấu hình trên môi trường chỉ định |
| TESTED | Đã kiểm thử theo phạm vi và ngày hiệu lực |
| RELEASED | Đã đưa vào môi trường vận hành theo phê duyệt |
| SUPERSEDED | Đã được thay thế bởi quy định/phiên bản mới |
| RETIRED | Không còn áp dụng; giữ lịch sử để truy vết |

Không chuyển từ SOURCE_COLLECTED sang CONFIGURED chỉ vì nhóm kỹ thuật đã tìm được một tỷ lệ trên tài liệu. Phải có bước xác nhận áp dụng và người chịu trách nhiệm.

## 5. Xác định phạm vi áp dụng trước khi cấu hình

Một quy định có thể chỉ áp dụng cho một loại giao dịch, một nhóm hàng, một địa điểm hoặc một pháp nhân có đăng ký cụ thể. Trước khi tạo tax code, phải xác định những yếu tố có thể ảnh hưởng tới kết quả.

### Ma trận áp dụng

| Chiều | Câu hỏi cần trả lời |
|---|---|
| Jurisdiction | Giao dịch thuộc thẩm quyền thuế nào? |
| Legal entity | Pháp nhân nào là bên bán, bên mua hoặc bên chịu nghĩa vụ? |
| Registration | Pháp nhân/chi nhánh có đăng ký hoặc tư cách áp dụng nào? |
| Branch/location | Địa điểm thực hiện, giao hàng hoặc cung cấp có ảnh hưởng không? |
| Transaction type | Bán hàng, mua hàng, dịch vụ, nhập khẩu, xuất khẩu, điều chỉnh hay hoàn trả? |
| Goods/services | Nhóm hàng/dịch vụ nào, có điều kiện phân loại đặc biệt không? |
| Counterparty | Khách hàng/nhà cung cấp có tư cách hoặc trạng thái thuế nào? |
| Place of supply | Địa điểm cung cấp/tiêu dùng được xác định ra sao? |
| Tax point | Ngày nào là ngày xác định nghĩa vụ theo quy tắc áp dụng? |
| Currency | Đồng tiền giao dịch, đồng tiền báo cáo và tỷ giá nào cần dùng? |
| Exemption/relief | Có điều kiện miễn, giảm, không chịu hoặc áp dụng cơ chế khác không? |
| Documentation | Cần hợp đồng, chứng từ, mã hàng, giấy phép hoặc bằng chứng nào? |

Không phải mọi quy định đều phụ thuộc tất cả chiều này. Ma trận giúp nhóm chuyên gia xác định điều kiện liên quan và ghi rõ các chiều không áp dụng, thay vì để developer tự suy đoán.

### Ví dụ về phạm vi pháp nhân

Giả sử một tập đoàn có pháp nhân TM01 và TM02. Cả hai dùng cùng một ERP nhưng:

- TM01 có đăng ký tại địa bàn A.
- TM02 có đăng ký tại địa bàn B.
- Một số loại giao dịch và hệ thống hóa đơn được quản lý tập trung, nhưng thông tin đăng ký và tài khoản hạch toán riêng.

Không được mặc định rằng tax code có cùng tên sẽ có cùng phạm vi, tài khoản hoặc mapping báo cáo ở hai pháp nhân. Cần kiểm tra đăng ký, địa điểm, loại giao dịch và quyết định thuế đã duyệt cho từng đơn vị.

## 6. Chuyển quy định thành logic xác định thuế

Thay vì chỉ tạo danh sách mã thuế, cần xác định **thứ tự đánh giá điều kiện** để ERP chọn đúng quy tắc.

Một luồng quyết định tổng quát:

~~~mermaid
flowchart TD
    A["Giao dịch phát sinh"] --> B["Xác định pháp nhân và đăng ký"]
    B --> C["Xác định loại giao dịch và địa điểm"]
    C --> D["Xác định hàng hóa/dịch vụ và đối tác"]
    D --> E["Xác định ngày tính thuế"]
    E --> F["Tra cứu quy tắc có hiệu lực"]
    F --> G{"Có điều kiện miễn/ngoại lệ?"}
    G -->|"Có"| H["Áp dụng nhánh đã được chuyên gia xác nhận"]
    G -->|"Không"| I["Áp dụng quy tắc thông thường đã duyệt"]
    H --> J["Tính thuế và mapping kế toán/báo cáo"]
    I --> J
    J --> K["Kiểm tra dữ liệu, chứng từ và audit"]
    K --> L["Ghi nhận giao dịch"]
~~~

### Trình tự xác định gợi ý

1. Xác định pháp nhân, chi nhánh và đăng ký có liên quan.
2. Xác định loại giao dịch và vai trò của doanh nghiệp trong giao dịch.
3. Xác định địa điểm cung cấp/giao hàng hoặc nơi chịu nghĩa vụ theo quy tắc.
4. Xác định hàng hóa/dịch vụ và phân loại đã được chủ dữ liệu xác nhận.
5. Xác định tư cách thuế của khách hàng/nhà cung cấp nếu có ảnh hưởng.
6. Xác định ngày tính thuế theo quy định đã duyệt.
7. Tra cứu điều kiện miễn, giảm, không chịu, khấu trừ hoặc cơ chế đặc biệt.
8. Chọn tax code có hiệu lực và tính cơ sở/thuế theo quy tắc.
9. Mapping tài khoản, hóa đơn, báo cáo và giao diện.
10. Lưu căn cứ, phiên bản rule và dữ liệu đầu vào đã dùng.

Nếu nhiều quy tắc có thể khớp cùng một giao dịch, phải định nghĩa thứ tự ưu tiên hoặc điều kiện loại trừ. Không để hệ thống chọn ngẫu nhiên theo thứ tự dòng trong bảng cấu hình.

## 7. Thiết kế danh mục tham số thuế

Một tax code cần đủ thông tin để tính, hạch toán, báo cáo, kiểm thử và truy vết.

| Thuộc tính | Ý nghĩa |
|---|---|
| Tax code | Mã ổn định trong ERP |
| Description | Mô tả dễ hiểu cho người dùng |
| Tax type | Loại thuế và vai trò đầu vào/đầu ra/khấu trừ |
| Jurisdiction | Thẩm quyền/quốc gia/khu vực |
| Applicability condition | Điều kiện giao dịch được áp dụng |
| Rate/type | Tỷ lệ, số tiền cố định, công thức hoặc cơ chế đặc biệt |
| Tax base | Cơ sở tính thuế và thành phần bao gồm/loại trừ |
| Inclusive/exclusive | Giá đã gồm hay chưa gồm thuế |
| Recoverability | Khả năng khấu trừ/thu hồi theo quy tắc được duyệt |
| Tax account | Tài khoản kế toán liên quan |
| Reporting mapping | Chỉ tiêu, dòng báo cáo hoặc mã kê khai |
| E-invoice mapping | Mã/nhãn/thuộc tính trên hóa đơn điện tử |
| Rounding rule | Quy tắc làm tròn và cấp độ tính |
| Effective from/to | Ngày bắt đầu và kết thúc hiệu lực |
| Legal source reference | ID nguồn quy định và điều khoản |
| Approval | Người xác nhận và quyết định |
| Version/status | Phiên bản, trạng thái và lịch sử |

### Không gộp các thuộc tính khác bản chất

- Thuế suất là một giá trị; điều kiện áp dụng là một tập logic.
- Tax code là mã nội bộ ERP; mã trên hóa đơn điện tử có thể khác.
- Tài khoản kế toán là mapping của doanh nghiệp; không phải nội dung văn bản pháp luật.
- Mức thuế có hiệu lực theo ngày; không nên sửa đè lịch sử để dùng giá trị mới.
- Thuế đầu vào được khấu trừ hay không có thể phụ thuộc hồ sơ và điều kiện khác với cách tính thuế trên hóa đơn.

Cần phân biệt **tax determination** (chọn quy tắc) với **tax calculation** (tính số tiền) và **tax posting/reporting** (hạch toán, kê khai). Ba lớp phải được kiểm thử riêng và end-to-end.

## 8. Ví dụ tính thuế giả định và kiểm tra kết quả

*Tất cả mã, mức thuế và số liệu trong ví dụ là giả định phục vụ học tập, không phải mức thuế hiện hành hoặc căn cứ áp dụng cho giao dịch thực tế.*

Giả sử chuyên gia thuế đã duyệt một quy tắc thử nghiệm:

- Pháp nhân: TM01.
- Nhóm hàng: ITEM-TAX-A.
- Ngày tính thuế trong giai đoạn thử: 01/01/2026 đến 31/12/2026.
- Tax code: TX-A.
- Tỷ lệ giả định: 8%.
- Giá bán chưa thuế: 100.000.000 VND.
- Giá chưa gồm thuế.
- Mapping tài khoản và báo cáo đã được phê duyệt riêng.

ERP tính:

- Cơ sở tính thuế: 100.000.000 VND.
- Thuế giả định: 100.000.000 × 8% = 8.000.000 VND.
- Tổng tiền: 108.000.000 VND.

Kết quả phải đồng thời đúng ở chứng từ, dòng thuế, bút toán, hóa đơn điện tử giả lập và báo cáo. Nếu chỉ tổng tiền đúng nhưng tài khoản thuế hoặc mã báo cáo sai, cấu hình chưa đạt.

### Kiểm tra giá đã gồm thuế

Nếu một giá trị 108.000.000 VND được xác định là **đã gồm thuế** theo đúng quy tắc giả định, ERP cần tính ngược cơ sở:

- Cơ sở trước thuế = 108.000.000 / 1,08 = 100.000.000 VND.
- Phần thuế = 8.000.000 VND.

Không áp dụng phép chia này cho mọi loại thuế hoặc cơ chế tính. Công thức phải theo quy tắc đã được chuyên gia xác nhận, đặc biệt khi có nhiều loại thuế, phí hoặc khoản điều chỉnh.

## 9. Ngày hiệu lực, giao dịch điều chỉnh và lịch sử

Quản lý ngày hiệu lực là một trong những điểm dễ sai nhất khi quy định thay đổi giữa kỳ.

Cần phân biệt:

- Ngày ban hành văn bản.
- Ngày văn bản có hiệu lực.
- Ngày kết thúc hiệu lực.
- Ngày giao dịch.
- Ngày cung cấp/giao hàng.
- Ngày lập hóa đơn.
- Ngày hạch toán.
- Ngày nộp/tờ khai.
- Ngày hệ thống nhận dữ liệu.

Ngày dùng để xác định thuế (*tax point*) phải được chuyên gia xác nhận cho từng loại giao dịch. Không mặc định ngày hạch toán ERP là ngày quyết định thuế.

### Quản lý phiên bản theo thời gian

| Phiên bản rule | Ngày hiệu lực từ | Ngày hiệu lực đến | Trạng thái |
|---|---|---|---|
| TX-A-v1 | 01/01/2026 | 30/06/2026 | Hết hiệu lực sau ngày kết thúc |
| TX-A-v2 | 01/07/2026 | 31/12/2026 | Hiệu lực trong giai đoạn sau |

Các ngày và phiên bản trên là giả định. Khi một quy định được thay đổi, tạo phiên bản mới hoặc bản ghi hiệu lực mới; không sửa đè giá trị cũ khiến giao dịch đã phát sinh bị tính lại theo quy tắc hiện tại.

### Giao dịch qua ranh giới ngày hiệu lực

Cần kiểm thử ít nhất:

- Giao dịch ngay trước ngày bắt đầu.
- Giao dịch đúng ngày bắt đầu.
- Giao dịch ngay sau ngày bắt đầu.
- Giao dịch đúng ngày kết thúc.
- Giao dịch sau ngày kết thúc.
- Hóa đơn điều chỉnh/hoàn trả liên quan giao dịch cũ.
- Giao dịch được nhập muộn sau khi quy tắc đã đổi.
- Giao dịch mở trong migration hoặc cutover.

Kết quả của các trường hợp điều chỉnh, thay thế hoặc giao dịch chuyển tiếp phải theo quy định và cách diễn giải đã duyệt. Không tự lấy tax code hiện tại để tính lại hóa đơn lịch sử.

## 10. Quy tắc làm tròn và độ chính xác

Làm tròn có thể tạo chênh lệch giữa cấp dòng, cấp hóa đơn và cấp báo cáo. ERP cần cấu hình đúng quy tắc được phê duyệt và bảo đảm các hệ thống liên quan dùng cách tính tương thích.

Các lựa chọn cần làm rõ:

- Làm tròn ở cấp dòng hay tổng chứng từ.
- Số chữ số thập phân của tiền tệ.
- Phương thức làm tròn (ví dụ half-up, half-even hoặc quy tắc khác).
- Cách xử lý thuế suất phần trăm, số tiền cố định và thuế nhiều thành phần.
- Cách phân bổ chênh lệch một đơn vị nhỏ giữa các dòng.
- Cách làm tròn khi chuyển đổi tiền tệ.
- Hệ thống nào là nguồn tính thuế chính thức.

### Ví dụ kiểm thử làm tròn

Giả sử một bài test dùng tiền tệ có hai chữ số thập phân, ba dòng hàng, mỗi dòng có cơ sở 0,34 đơn vị và tỷ lệ giả định 10%.

- Tính từng dòng: 0,34 × 10% = 0,034; làm tròn hai chữ số thành 0,03 mỗi dòng; tổng thuế = 0,09.
- Tính trên tổng: (0,34 × 3) × 10% = 0,102; làm tròn hai chữ số thành 0,10.

Chênh lệch 0,01 là có thể xảy ra khi quy tắc làm tròn khác nhau. Ví dụ chỉ minh họa kỹ thuật; phương pháp được sử dụng trong thực tế phải được chuyên gia xác nhận theo quy định và chuẩn kế toán áp dụng. Test cần so sánh ERP, hệ thống hóa đơn và báo cáo thuế để tránh mỗi nơi tính một cách.

## 11. Bản địa hóa ngoài thuế

Bản địa hóa (*localization*) có thể bao gồm nhiều yêu cầu khác ngoài tax code. Mỗi yêu cầu phải được phân loại và xác minh nguồn tương ứng.

| Nhóm | Ví dụ | Điểm cần xác minh |
|---|---|---|
| Hóa đơn điện tử | Mã loại hóa đơn, trường bắt buộc, quy trình gửi/nhận | Quy định và đặc tả chính thức đang có hiệu lực |
| Định danh pháp nhân | Tên pháp lý, mã số đăng ký, mã số thuế, địa chỉ | Hồ sơ đăng ký và yêu cầu cơ quan quản lý |
| Ngôn ngữ | Ngôn ngữ hóa đơn, chứng từ, báo cáo | Quy định bắt buộc và nhu cầu song ngữ |
| Tiền tệ | Đồng tiền giao dịch, báo cáo, tỷ giá | Quy định kế toán/thuế và chính sách doanh nghiệp |
| Ngày giờ | Múi giờ, ngày chốt, định dạng | Quy định địa phương và vận hành liên đơn vị |
| Số chứng từ | Dãy số, ký hiệu, quy tắc theo pháp nhân | Quy định về đánh số và kiểm soát nội bộ |
| Báo cáo | Biểu mẫu, chỉ tiêu, kỳ kê khai | Phiên bản biểu mẫu và thời gian áp dụng |
| Khấu trừ/giữ lại | Cơ chế khấu trừ, chứng từ và thời điểm | Loại giao dịch, đối tượng và điều kiện |
| Hải quan | Mã hàng, xuất xứ, trị giá, tờ khai | Đặc tả và quy định hải quan áp dụng |
| Lưu trữ | Thời hạn, định dạng và khả năng truy xuất | Nghĩa vụ lưu trữ và chính sách dữ liệu |

Không nên coi mọi yêu cầu trình bày là nghĩa vụ pháp lý. Ví dụ, một doanh nghiệp có thể chọn mẫu báo cáo nội bộ song ngữ; đó là chính sách vận hành nếu không có quy định bắt buộc. Sổ yêu cầu phải nêu rõ nguồn và lý do phân loại.

## 12. Cấu hình nhiều pháp nhân và chi nhánh

Một hệ thống ERP có thể phục vụ nhiều pháp nhân, nhưng các pháp nhân có thể có đăng ký, hoạt động, tài khoản, địa điểm và nghĩa vụ báo cáo khác nhau.

### Ma trận phân tách

| Chiều | Cách quản lý |
|---|---|
| Legal entity | Gắn tax registration, mã số và thông tin pháp lý đúng pháp nhân |
| Branch/site | Xác định địa điểm và đăng ký phụ thuộc nếu có |
| Business unit | Phân biệt đơn vị nghiệp vụ với pháp nhân pháp lý |
| Tax jurisdiction | Xác định thẩm quyền theo quy định đã xác minh |
| Tax code | Dùng mã nội bộ có phạm vi rõ; không tái sử dụng mù quáng |
| Tax account | Mapping theo chart of accounts và chính sách kế toán được duyệt |
| Reporting unit | Phân định nơi lập và tổng hợp báo cáo |
| E-invoice profile | Hồ sơ kết nối/chữ ký/định danh theo pháp nhân và môi trường |
| Approval owner | Chủ nghiệp vụ và chủ thuế/pháp chế của đơn vị |
| Effective period | Ngày hiệu lực của đăng ký và rule |

### Không dùng một cờ quốc gia để quyết định mọi thứ

Một trường như COUNTRY = VN không đủ để xác định toàn bộ thuế. Còn có thể cần pháp nhân, địa điểm, loại giao dịch, loại hàng/dịch vụ, tình trạng đăng ký và ngày hiệu lực. Tương tự, một tax code tên “VAT_STANDARD” không đủ nếu cùng mã được gán nhầm cho pháp nhân, tài khoản hoặc báo cáo khác nhau.

### Giao dịch liên công ty

Với giao dịch liên công ty, phải xác định riêng:

- Pháp nhân bán và pháp nhân mua.
- Nơi cung cấp/giao hàng và vai trò của từng bên.
- Hồ sơ giao dịch liên công ty.
- Quy tắc giá, tiền tệ và ngày ghi nhận.
- Thuế đầu ra của bên bán và cách xử lý đầu vào của bên mua.
- Mapping chứng từ, báo cáo và đối soát giữa hai sổ.

Không giả định hai phía có cùng tax code hoặc cùng ngày ghi nhận. Phải kiểm thử hai pháp nhân như hai chủ thể riêng và kiểm tra kết quả hợp nhất.

## 13. Vai trò và trách nhiệm phê duyệt

Không nên để developer tự quyết định cách hiểu quy định hoặc tự tạo mức thuế từ một email.

| Vai trò | Trách nhiệm |
|---|---|
| Tax specialist / tax owner | Xác minh nguồn, phạm vi áp dụng và cách diễn giải thuế |
| Legal/compliance | Rà soát căn cứ pháp lý, sửa đổi, chuyển tiếp và rủi ro tuân thủ |
| Business process owner | Xác nhận quy trình, dữ liệu và trường hợp sử dụng |
| Data owner/steward | Xác nhận phân loại hàng hóa, dịch vụ, đối tác và pháp nhân |
| Solution architect | Chuyển yêu cầu đã duyệt thành thiết kế và rule ERP |
| Functional consultant | Cấu hình, ghi mapping và hướng dẫn kiểm thử |
| Integration owner | Mapping với hóa đơn điện tử, kê khai, hải quan và hệ thống ngoài |
| Finance/accounting owner | Xác nhận tài khoản, hạch toán, báo cáo và đối soát |
| Test lead | Xây dựng test coverage, dữ liệu, bằng chứng và defect |
| PM/PMO/change manager | Quản lý baseline, lịch, CR, phụ thuộc và release |
| Operations owner | Theo dõi hiệu lực, lỗi, cập nhật và vận hành sau go-live |

### Phân tách trách nhiệm

- Người nghiên cứu quy định không tự phê duyệt kết luận nếu quy chế yêu cầu người khác xác nhận.
- Người cấu hình không tự ký duyệt cách diễn giải thuế.
- Người lập hóa đơn không được sửa tax code trọng yếu ngoài quyền.
- Người quản trị hệ thống không tự tạo ngoại lệ nghiệp vụ.
- Người ký báo cáo cần có trách nhiệm và quyền phù hợp theo quy định nội bộ.

Ma trận RACI và thẩm quyền thực tế phải theo điều lệ dự án, chính sách doanh nghiệp và quy định pháp lý; không có một cấu trúc ký duyệt chung cho mọi tổ chức.

## 14. Quy trình từ quy định đến cấu hình được phát hành

Một luồng quản lý nên có các bước và cổng rõ:

1. **Discover:** phát hiện quy định mới hoặc yêu cầu địa phương.
2. **Collect:** thu thập văn bản, sửa đổi, hướng dẫn và đặc tả chính thức.
3. **Verify:** xác minh nguồn, hiệu lực, phạm vi và điều kiện.
4. **Interpret:** tax/legal owner phê duyệt cách áp dụng vào giao dịch.
5. **Translate:** solution/functional team lập decision table và mapping ERP.
6. **Review:** kế toán, dữ liệu, tích hợp, bảo mật và nghiệp vụ rà soát tác động.
7. **Configure:** cấu hình ở môi trường thấp, giữ version và nguồn tham chiếu.
8. **Test:** kiểm thử ngày hiệu lực, biên, ngoại lệ, hạch toán, hóa đơn và báo cáo.
9. **Approve release:** cấp có thẩm quyền chấp thuận triển khai và kế hoạch chuyển đổi.
10. **Deploy/monitor:** phát hành, theo dõi giao dịch đầu tiên và xử lý ngoại lệ.
11. **Retain evidence:** lưu nguồn, diễn giải, cấu hình, test, phê duyệt và lịch sử.

~~~mermaid
flowchart TD
    A["Phát hiện quy định/yêu cầu địa phương"] --> B["Thu thập nguồn chính thức"]
    B --> C["Kiểm tra hiệu lực và phạm vi"]
    C --> D{"Đủ căn cứ?"}
    D -- "Chưa" --> E["Bổ sung nguồn hoặc xin ý kiến chuyên môn"]
    E --> B
    D -- "Đủ" --> F["Tax/Legal phê duyệt diễn giải"]
    F --> G["Thiết kế decision table và tham số ERP"]
    G --> H["Review kế toán, dữ liệu, tích hợp, nghiệp vụ"]
    H --> I["Cấu hình và kiểm thử"]
    I --> J{"Đạt tiêu chí?"}
    J -- "Không" --> K["Defect, sửa và kiểm thử lại"]
    K --> I
    J -- "Có" --> L["Phê duyệt release"]
    L --> M["Triển khai và theo dõi"]
    M --> N["Lưu bằng chứng và rà soát hiệu lực"]
~~~

Nếu chưa đủ căn cứ, trạng thái phải là UNDER_REVIEW hoặc tương đương. Không được điền một tỷ lệ tạm vào PROD rồi chờ xác minh sau.

## 15. Quản lý thay đổi khi quy định được sửa đổi

Quy định thuế và yêu cầu địa phương có thể thay đổi theo thời gian. Cần có quy trình theo dõi và phân tích ảnh hưởng định kỳ, không chờ người dùng phát hiện hóa đơn sai.

### Khi phát hiện văn bản mới

- Ghi nhận nguồn và ngày phát hiện.
- Kiểm tra văn bản gốc, sửa đổi, thay thế và điều khoản chuyển tiếp.
- Xác định ngày hiệu lực và giao dịch bị ảnh hưởng.
- Phân tích pháp nhân, chi nhánh, hàng/dịch vụ, hợp đồng và kỳ báo cáo.
- Xác định tham số, mẫu hóa đơn, mapping, tài khoản và báo cáo phải đổi.
- Ước lượng tác động tới giao dịch đang mở, dữ liệu lịch sử và tích hợp.
- Lập CR hoặc regulatory change record, chỉ định owner và hạn hoàn thành.
- Phê duyệt cách xử lý, kiểm thử và kế hoạch triển khai.
- Giữ phiên bản cũ và tạo phiên bản mới có ngày hiệu lực.

### Không sửa đè quy tắc lịch sử

Giả sử tax code TX-A-v1 áp dụng trước ngày X và TX-A-v2 áp dụng từ ngày X theo một quy định mới đã được xác nhận. ERP phải giữ cả hai phiên bản và chọn đúng theo ngày tính thuế cùng điều kiện giao dịch. Không cập nhật tỷ lệ trên TX-A-v1 rồi tính lại mọi hóa đơn cũ bằng tỷ lệ mới.

### Xử lý giao dịch chuyển tiếp

Cần có quyết định rõ đối với:

- Đơn hàng đã ký trước ngày hiệu lực nhưng giao sau ngày đó.
- Hóa đơn lập sau nhưng hàng đã giao trước.
- Hóa đơn điều chỉnh cho chứng từ thuộc quy định cũ.
- Giao dịch trả hàng/chiết khấu liên quan nhiều kỳ.
- Giao dịch đã nạp vào ERP nhưng chưa lập hóa đơn.
- Giao dịch được nhập muộn hoặc sửa sau khi kỳ đã khóa.

Không tự suy đoán thời điểm áp dụng từ ngày đơn hàng hoặc ngày nhập ERP. Dùng tiêu chí tax point và quy định chuyển tiếp do chuyên gia xác nhận.

## 16. Kiểm thử cấu hình thuế và bản địa hóa

Kiểm thử phải chứng minh không chỉ tính đúng số tiền mà còn chọn đúng rule, đúng pháp nhân, đúng ngày, đúng tài khoản, đúng hóa đơn và đúng báo cáo.

### Nhóm kiểm thử

| Nhóm | Mục tiêu |
|---|---|
| Positive | Giao dịch đủ điều kiện được chọn đúng tax code |
| Negative | Giao dịch không đủ điều kiện không được áp dụng nhầm rule |
| Boundary | Ngày, ngưỡng, số lượng và giá trị tại ranh giới |
| Effective date | Trước/trong/sau thời điểm hiệu lực |
| Entity isolation | Không dùng rule của pháp nhân khác |
| Calculation | Cơ sở, tỷ lệ, số tiền, thuế đã gồm/chưa gồm |
| Rounding | Cấp dòng, cấp chứng từ, nhiều tiền tệ |
| Posting | Tài khoản và kỳ kế toán đúng |
| E-invoice | Mapping trường, mã, nội dung và phản hồi |
| Reporting | Số liệu kê khai khớp sổ và chứng từ |
| Integration | Gửi/nhận, retry, chống trùng và xử lý lỗi |
| Regression | Quy tắc cũ và pháp nhân khác không bị ảnh hưởng |

### Bộ test minh họa

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| TAX-01 | TM01, ITEM-TAX-A, ngày trong hiệu lực TX-A | Chọn đúng TX-A |
| TAX-02 | Giao dịch trước ngày bắt đầu TX-A | Không dùng phiên bản chưa hiệu lực |
| TAX-03 | Giao dịch đúng ngày bắt đầu | Áp dụng theo quy tắc ngày đã duyệt |
| TAX-04 | Giao dịch sau ngày kết thúc | Không tiếp tục dùng rule hết hiệu lực |
| TAX-05 | TM02 có đăng ký/phạm vi khác | Không tự áp dụng cấu hình TM01 |
| TAX-06 | Hàng hóa không thuộc nhóm đủ điều kiện | Không chọn TX-A |
| TAX-07 | Giá đã gồm thuế | Tách cơ sở và thuế đúng quy tắc |
| TAX-08 | Hóa đơn điều chỉnh giao dịch cũ | Xử lý theo rule và ngày áp dụng đã xác nhận |
| TAX-09 | Làm tròn ở cấp dòng và tổng chứng từ | Kết quả khớp phương pháp được phê duyệt |
| TAX-10 | Tạo hóa đơn điện tử từ ERP | Mapping mã/thuộc tính và tổng tiền đúng |
| TAX-11 | Ghi sổ cái và báo cáo thuế | Khớp tài khoản và chỉ tiêu |
| TAX-12 | Gửi lại phản hồi cổng hóa đơn | Không tạo hóa đơn hoặc bút toán trùng |

Mỗi test cần lưu môi trường, phiên bản cấu hình, dữ liệu đầu vào, nguồn yêu cầu, expected/actual, log đã che thông tin nhạy cảm, người thực hiện và người xác nhận.

## 17. Kiểm thử tích hợp hóa đơn điện tử và hệ thống kê khai

Khi ERP kết nối nền tảng hóa đơn hoặc kê khai, phải kiểm thử cả dữ liệu và trạng thái giao dịch.

### Các điểm cần xác nhận

- Mã số pháp nhân/đơn vị phát hành.
- Mã loại hóa đơn và mẫu/ký hiệu theo yêu cầu áp dụng.
- Ngày lập, ngày ký, thời điểm gửi và thời điểm nhận kết quả.
- Thông tin người mua/bán và các trường bắt buộc.
- Cơ sở tính thuế, tiền thuế, tổng tiền và tiền tệ.
- Mã thuế/nhãn thuế tương ứng giữa ERP và cổng.
- Quy tắc sửa, thay thế, điều chỉnh hoặc hủy.
- Chữ ký số/chứng thư và thời hạn.
- Trạng thái tiếp nhận, từ chối, chờ xử lý và phản hồi.
- Cơ chế retry và chống tạo chứng từ trùng.

### Tách trạng thái truyền và trạng thái pháp lý/nghiệp vụ

Một thông điệp gửi thành công chưa chắc hóa đơn đã được cơ quan/cổng tiếp nhận hợp lệ. Cần phân biệt:

- Đã tạo hóa đơn trong ERP.
- Đã ký theo quy trình.
- Đã gửi khỏi ERP.
- Cổng đã nhận thông điệp.
- Cổng chấp nhận hoặc từ chối.
- Hóa đơn có hiệu lực theo quy trình áp dụng.
- Đã ghi sổ và đối soát.

Các tên trạng thái cụ thể phụ thuộc hệ thống và quy định. Không coi HTTP 200 hoặc ACK truyền tải là bằng chứng duy nhất cho trạng thái hóa đơn hợp lệ.

## 18. Migration dữ liệu thuế và chứng từ lịch sử

Thay đổi hoặc thiết lập tax parameter cần được tính tới trong kế hoạch migration.

### Đối tượng cần rà soát

- Tax registration của pháp nhân và chi nhánh.
- Danh mục tax code cũ và mới.
- Mapping tài khoản thuế.
- Master hàng hóa/dịch vụ và nhóm thuế.
- Master khách hàng/nhà cung cấp và thông tin liên quan.
- Hóa đơn chưa phát hành, hóa đơn đang chờ xử lý.
- Công nợ mở, khoản khấu trừ và chứng từ điều chỉnh.
- Số dư tài khoản thuế và số liệu kê khai.
- Lịch sử chứng từ cần tra cứu/lưu trữ.
- Mapping mã và trường giữa ERP cũ, ERP mới và cổng ngoài.

### Nguyên tắc migration

1. Lưu nguồn, ngày chốt và phiên bản mapping.
2. Phân biệt giao dịch lịch sử với giao dịch mới theo ngày hiệu lực.
3. Không gán tax code mới cho toàn bộ lịch sử chỉ vì mã cũ không còn dùng cho giao dịch mới.
4. Giữ liên kết chứng từ nguồn–đích và dữ liệu điều chỉnh.
5. Đối soát số lượng, cơ sở tính thuế, tiền thuế, tài khoản, pháp nhân và kỳ.
6. Có danh sách ngoại lệ và quyết định xử lý do chủ thuế/kế toán phê duyệt.
7. Chạy rehearsal trước cutover và kiểm tra delta.
8. Lưu bằng chứng sign-off trước khi mở giao dịch thật.

### Đối soát nhiều chiều

Không chỉ so tổng tiền thuế. Cần đối chiếu theo pháp nhân, kỳ, loại thuế, tax code, tài khoản, hóa đơn, tiền tệ và trạng thái. Tổng tiền có thể khớp trong khi một pháp nhân ghi thiếu và pháp nhân khác ghi thừa.

## 19. Cutover và vận hành khi quy định thay đổi gần ngày go-live

Nếu có thay đổi pháp lý sát cutover, phải đánh giá tác động và khả năng kiểm thử. Không tự động đưa một cấu hình chưa được xác nhận vào môi trường thật.

### Cổng trước cutover

- Nguồn quy định và cách diễn giải đã được phê duyệt.
- Tax code, effective date, account mapping và report mapping đã được review.
- SIT/UAT và regression liên quan đã đạt.
- Hóa đơn điện tử/giao diện đã được thử trên môi trường tương ứng.
- Giao dịch mở và giao dịch chuyển tiếp có phương án.
- Chủ thuế, kế toán và chủ quy trình ký xác nhận.
- Runbook có cách xử lý giao dịch sai, rollback/forward recovery và liên hệ escalation.
- Đội vận hành biết cách kiểm tra phiên bản rule đang áp dụng.

### Nếu chưa đủ bằng chứng

Có thể cần giữ lại go-live của phạm vi liên quan, chuyển wave, giới hạn loại giao dịch hoặc dùng phương án được phép và đã duyệt. Mọi workaround phải có căn cứ, owner, giới hạn, thời hạn và kiểm soát bù. Không tự áp dụng mức thuế ước đoán để giữ tiến độ.

### Giao dịch đầu tiên sau release

Theo dõi một tập giao dịch có đại diện cho các loại thuế và pháp nhân trọng yếu:

- Tax code được chọn đúng.
- Cơ sở, số thuế và tổng tiền khớp.
- Bút toán đúng tài khoản/kỳ.
- Hóa đơn hoặc thông điệp ngoài được tiếp nhận theo trạng thái mong đợi.
- Báo cáo phản ánh đúng.
- Không có giao dịch trùng khi retry.
- Bằng chứng được lưu theo mã release và version cấu hình.

## 20. Quản lý ngoại lệ và xử lý khi chưa đủ căn cứ

Không phải mọi tình huống đều có thể tự động phân loại. ERP cần có cơ chế chặn hoặc đưa giao dịch vào hàng chờ khi thiếu dữ liệu quan trọng.

| Tình huống | Hành động phù hợp |
|---|---|
| Thiếu mã phân loại hàng/dịch vụ | Chặn xác định thuế hoặc chuyển data owner xác minh |
| Không rõ pháp nhân chịu nghĩa vụ | Chuyển chủ nghiệp vụ/tax owner; không tự chọn mặc định |
| Nguồn pháp lý chưa xác minh | Giữ yêu cầu UNDER_REVIEW, không phát hành cấu hình |
| Hai nguồn diễn giải mâu thuẫn | Chuyển tax/legal owner và lưu vấn đề cần giải quyết |
| Ngày giao dịch nằm sát mốc hiệu lực | Áp dụng tax point đã duyệt; lưu căn cứ và thời gian |
| Cổng hóa đơn từ chối | Lưu mã lỗi, sửa nguyên nhân và gửi lại theo quy trình |
| Sai mapping tài khoản | Dừng hạch toán/đưa vào ngoại lệ, không tự chuyển tài khoản |
| Giao dịch lịch sử bị tính lại theo rule mới | Dừng xử lý, xác định phiên bản rule và ngày áp dụng |
| Dữ liệu migration thiếu chứng từ | Ghi ngoại lệ, owner, giá trị ảnh hưởng và quyết định cutover |

### Quy tắc fail closed

Nếu thiếu thông tin quyết định thuế hoặc có xung đột giữa các điều kiện trọng yếu, hệ thống nên chặn giao dịch hoặc yêu cầu người có quyền xử lý, thay vì âm thầm chọn một mã mặc định. Nếu doanh nghiệp cho phép một mặc định, mặc định đó phải được tax owner xác nhận, có giới hạn và được kiểm thử.

Không cho phép người dùng tùy ý đổi tax code để vượt lỗi. Mọi override phải có lý do, quyền, bằng chứng và audit trail.

## 21. Hồ sơ bằng chứng và truy vết

Một quyết định cấu hình phải trả lời được: **quy định nào, áp dụng cho ai, từ ngày nào, được hiểu ra sao, cấu hình ở đâu, ai duyệt và đã kiểm thử thế nào?**

### Chuỗi truy vết mẫu

~~~text
Văn bản/điều khoản chính thức
          |
          v
LEGAL-REQ-TAX-014
          |
          v
TAX-DEC-014: cách áp dụng đã được duyệt
          |
          +--> Applicability matrix theo pháp nhân/giao dịch
          |
          v
CFG-TAX-TX-A-v2
          |
          +--> Account mapping
          +--> E-invoice mapping
          +--> Tax reporting mapping
          |
          v
SIT-TAX-01..12 / UAT-TAX-01..n
          |
          v
Release record / effective date
          |
          v
Giao dịch, bút toán, hóa đơn và báo cáo
~~~

Mã trong sơ đồ là ví dụ. Hồ sơ thực tế cần link tới tài liệu chính thức, phiên bản cấu hình và bằng chứng kiểm thử đã được kiểm soát.

### Thành phần hồ sơ cần lưu

- Bản nguồn hoặc đường dẫn chính thức cùng thông tin phiên bản.
- Điều khoản và ghi chú về hiệu lực/sửa đổi.
- Biên bản/ý kiến xác nhận cách áp dụng.
- Decision table và applicability matrix.
- Tax code, account, report, invoice và integration mapping.
- CR, release và cấu hình trước/sau.
- Kết quả SIT/UAT, dữ liệu thử và đối soát.
- Phê duyệt của chủ thuế, kế toán, nghiệp vụ và cấp release.
- Danh sách giao dịch ngoại lệ và quyết định xử lý.
- Lịch sử thay thế và ngày rà soát tiếp theo.

Không chỉ lưu ảnh chụp màn hình tax code. Ảnh không cho biết căn cứ, ngày hiệu lực, người duyệt hay cấu hình đang chạy ở môi trường nào.

## 22. Chỉ số giám sát quản trị thuế và bản địa hóa

| Chỉ số | Ý nghĩa |
|---|---|
| Legal source coverage | Yêu cầu có nguồn chính thức và điều khoản / tổng yêu cầu đang áp dụng |
| Approved interpretation coverage | Quy tắc có cách diễn giải được duyệt / tổng quy tắc cần xác nhận |
| Effective-date accuracy | Quy tắc được áp dụng đúng thời điểm qua kiểm thử và giao dịch mẫu |
| Unmapped tax codes | Mã thuế chưa có mapping tài khoản/báo cáo/hóa đơn đầy đủ |
| Tax determination exceptions | Giao dịch không xác định được rule hoặc bị override |
| Tax reconciliation variance | Chênh lệch giữa giao dịch, sổ cái, hóa đơn và báo cáo |
| Regulatory change lead time | Thời gian từ phát hiện văn bản đến cấu hình/test/release |
| Expired rule usage | Số giao dịch sử dụng rule hết hiệu lực |
| E-invoice rejection rate | Tỷ lệ hóa đơn bị cổng từ chối theo nguyên nhân |
| Open localization defects | Lỗi bản địa hóa còn mở theo pháp nhân/wave |
| Override frequency | Số lần người dùng thay tax code hoặc rule mặc định |
| Evidence completeness | Hồ sơ có nguồn, diễn giải, approval, test và release đầy đủ |

Mỗi chỉ số phải có phạm vi, kỳ đo, mẫu số, nguồn dữ liệu và owner. Không đánh giá chất lượng tuân thủ chỉ bằng số lượng hóa đơn được phát hành thành công; cần kiểm tra đúng căn cứ, đúng pháp nhân và đúng số liệu.

## 23. Bài tập vận dụng

### Đề bài

Một chương trình ERP triển khai cho hai pháp nhân giả định TM01 và TM02. Nhóm cấu hình nhận được các thông tin sau:

- Bộ phận nghiệp vụ đề nghị tạo mã TX-LOCAL với một tỷ lệ thuế được ghi trong email.
- Một tài liệu của nhà cung cấp ERP nói mã TX-LOCAL có thể dùng cho cả hai pháp nhân.
- Chuyên gia thuế mới xác nhận yêu cầu cho TM01, nhưng chưa kết luận cho TM02.
- Một văn bản chính thức được gửi cho dự án có ngày ban hành trước ngày áp dụng; ngày hiệu lực và điều khoản chuyển tiếp cần được kiểm tra.
- Một số hóa đơn có ngày giao hàng trước mốc hiệu lực, nhưng ngày lập hóa đơn sau mốc đó.
- Hệ thống báo cáo và cổng hóa đơn có mapping riêng cho từng pháp nhân.

**Yêu cầu:**

1. Phân loại các thông tin đã nhận thành nguồn pháp lý, tham khảo nhà cung cấp, yêu cầu nghiệp vụ và kết luận chuyên môn.
2. Liệt kê dữ kiện còn thiếu trước khi tạo TX-LOCAL.
3. Xác định vì sao chưa thể áp dụng TX-LOCAL cho TM02.
4. Nêu cách xác định ngày áp dụng cho các hóa đơn có ngày giao hàng và ngày lập khác nhau.
5. Thiết kế các trường của tax parameter và nguồn tham chiếu phải lưu.
6. Đề xuất tối thiểu sáu test case, trong đó có hai pháp nhân, ngày trước/sau hiệu lực và hóa đơn điều chỉnh.
7. Nêu điều kiện chặn release nếu mapping báo cáo hoặc cổng hóa đơn chưa được xác nhận.

### Gợi ý tự đối chiếu

- Email của nghiệp vụ là yêu cầu/đầu mối, không đủ để xác lập mức thuế.
- Tài liệu nhà cung cấp giải thích khả năng cấu hình, không thay căn cứ pháp lý.
- Kết luận cho TM01 không tự mở rộng sang TM02.
- Cần kiểm tra văn bản gốc, văn bản sửa đổi, ngày hiệu lực, điều khoản chuyển tiếp và tax point của từng loại giao dịch.
- Không chọn ngày lập hóa đơn hoặc ngày giao hàng theo suy đoán; tax/legal owner phải xác nhận quy tắc áp dụng.
- Tax parameter cần jurisdiction, legal entity, applicability, tax base/rate, account, report/e-invoice mapping, rounding, effective dates, source reference, version và approval.
- Test cần kiểm tra TM01, TM02, giao dịch trước mốc, đúng mốc, sau mốc, điều chỉnh lịch sử, tax calculation và mapping.
- Nếu chưa có mapping báo cáo/cổng hóa đơn hoặc chưa xác nhận TM02, giữ phạm vi tương ứng ở trạng thái chưa sẵn sàng; không phát hành một cấu hình dùng chung chỉ để kịp lịch.

## 24. Checklist trước khi phát hành tham số thuế/bản địa hóa

### Nguồn và cách diễn giải

- [ ] Có văn bản/nguồn chính thức và điều khoản cụ thể.
- [ ] Đã kiểm tra sửa đổi, thay thế, ngày hiệu lực và chuyển tiếp.
- [ ] Đã xác định đúng jurisdiction, pháp nhân, chi nhánh và giao dịch.
- [ ] Có cách diễn giải được tax/legal owner phê duyệt.
- [ ] Đã phân biệt nghĩa vụ pháp lý với chính sách nội bộ và yêu cầu trình bày.

### Cấu hình

- [ ] Tax code và điều kiện áp dụng rõ.
- [ ] Tax base, rate/type, inclusive/exclusive và rounding được duyệt.
- [ ] Account, e-invoice và reporting mapping đầy đủ.
- [ ] Effective from/to và version được quản lý.
- [ ] Không dùng chung mã/phạm vi giữa pháp nhân nếu chưa có căn cứ.
- [ ] Có audit, quyền override và xử lý ngoại lệ.

### Kiểm thử và phát hành

- [ ] Có positive, negative, boundary và effective-date tests.
- [ ] Có test tính thuế, hạch toán, hóa đơn, báo cáo và tích hợp.
- [ ] Có kiểm thử hồi quy các pháp nhân/quy tắc khác.
- [ ] Migration và giao dịch mở được đánh giá.
- [ ] Cutover/release có người duyệt và kế hoạch khôi phục.
- [ ] Bằng chứng đúng version, environment và người xác nhận.

### Vận hành

- [ ] Có owner theo dõi thay đổi quy định.
- [ ] Có ngày rà soát và cảnh báo hiệu lực.
- [ ] Có quy trình xử lý giao dịch không xác định được tax rule.
- [ ] Có đối soát định kỳ giữa ERP, hóa đơn, sổ cái và báo cáo.
- [ ] Có hướng dẫn cho người dùng và đội hỗ trợ.
- [ ] Có lịch sử phiên bản và quy trình thay thế rule cũ.

## 25. Ghi nhớ

Tham số thuế và yêu cầu địa phương chỉ đáng tin khi được chuyển từ **nguồn đã kiểm chứng**, qua **cách diễn giải có thẩm quyền**, thành **quy tắc áp dụng rõ phạm vi**, rồi mới cấu hình, kiểm thử và phát hành. Một tỷ lệ thuế hoặc một mã địa phương không thể đứng riêng: nó cần pháp nhân, giao dịch, ngày hiệu lực, điều kiện, tài khoản, hóa đơn, báo cáo và bằng chứng.

Trong triển khai ERP nhiều pháp nhân, phải giữ ranh giới giữa đơn vị pháp lý, địa điểm, hệ thống và môi trường; quản lý phiên bản theo thời gian; kiểm tra giao dịch chuyển tiếp; và đối soát từ chứng từ tới sổ cái/báo cáo. Khi căn cứ chưa rõ hoặc mapping chưa hoàn chỉnh, cần giữ trạng thái chờ xác minh hoặc chặn phạm vi liên quan theo thẩm quyền. Cách làm này giúp hệ thống thực thi đúng yêu cầu đã được xác nhận và duy trì được bằng chứng trong kiểm thử, cutover, nghiệm thu và vận hành.

