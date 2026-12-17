# Phân biệt thao tác SAP GUI, ứng dụng Fiori và công cụ cấu hình theo môi trường

## 1. Nhận diện đúng việc trước khi chọn màn hình

Một functional có thể mở chứng từ trên SAP GUI, thực hiện nghiệp vụ từ SAP Fiori launchpad và thiết lập quy tắc bằng một công cụ cấu hình. Các hoạt động này có liên quan nhưng không đồng nghĩa với nhau.

Cần tách ba câu hỏi:

1. **Đang làm loại công việc nào?** Ghi nhận giao dịch, xem dữ liệu, quản lý dữ liệu chủ hay thay đổi quy tắc?
2. **Đang dùng giao diện hoặc ứng dụng nào?** SAP GUI, ứng dụng web theo trải nghiệm Fiori hay giao dịch cổ điển được mở trong trình duyệt?
3. **Đang làm trên môi trường nào?** Hệ thống, edition, release, client hoặc tenant và vai trò nào?

Trong **SAP_FUNCTIONAL**, mục tiêu của việc sử dụng công cụ là thực hiện và kiểm chứng đúng nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Một thao tác hoàn tất trên màn hình phải được nối với dữ liệu chủ, chứng từ, trạng thái và bút toán liên quan khi nghiệp vụ có tác động kế toán.

Bài này giúp người học chọn đúng điểm vào, phân biệt thay đổi giao diện với thay đổi nghiệp vụ, đồng thời ghi lại các bước đủ rõ để người khác thực hiện trên đúng môi trường.

## 2. SAP GUI: giao diện không tự quyết định loại công việc

### 2.1. SAP GUI là gì?

SAP GUI cung cấp giao diện tương tác với các ứng dụng trong hệ thống SAP dựa trên nền tảng ABAP. Các biến thể thường gặp là SAP GUI for Windows, SAP GUI for Java và SAP GUI for HTML. Biến thể HTML cho phép làm việc qua trình duyệt với giao diện giao dịch cổ điển. [SAP Learning — SAP GUI and SAP Logon](https://learning.sap.com/courses/technical-implementation-and-operation-i-of-sap-s-4hana-and-sap-business-suite/describing-sap-gui-and-sap-logon).

Điều này có hai hệ quả thực hành:

- Đang dùng trình duyệt chưa đủ để kết luận đang chạy một ứng dụng Fiori có thiết kế mới.
- Một hướng dẫn cho biến thể desktop có thể cần được điều chỉnh khi chạy trên trình duyệt; cần kiểm chứng thao tác thay vì giả định mọi thành phần hiển thị hoàn toàn giống nhau.

### 2.2. Transaction code là điểm vào, không phải ý nghĩa nghiệp vụ đầy đủ

Transaction code, thường gọi là mã giao dịch hoặc t-code, giúp mở một chức năng trong hệ thống có hỗ trợ. Chức năng có thể dùng để xem, tạo hoặc thay đổi dữ liệu, thực hiện nghiệp vụ, quản trị hoặc cấu hình.

Biết mã chưa đủ để biết hành động có phù hợp hay không. Cần biết ngữ cảnh, chế độ, tham chiếu và kết quả mong đợi. Cùng một điểm vào có thể hỗ trợ nhiều nghiệp vụ; chọn sai loại hành động bên trong vẫn có thể tạo kết quả sai.

Ví dụ, MIGO là điểm vào quen thuộc cho các nghiệp vụ biến động hàng hóa trên những hệ thống hỗ trợ. Tài liệu SAP cũng mô tả ứng dụng Post Goods Movement với App ID MIGO. Vì vậy, không nên phân loại chỉ bằng hình thức mã hoặc cho rằng mã giao dịch không thể xuất hiện trong danh mục ứng dụng. [SAP Help — Post Goods Movement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/38b1ba53422bb54ce10000000a174cb4.html).

### 2.3. Cùng SAP GUI có thể dùng cho nghiệp vụ và cấu hình

Một thủ kho dùng giao diện giao dịch để nhận hàng đang ghi nhận sự kiện nghiệp vụ. Một functional vào hoạt động customizing để thay đổi quy tắc đang làm cấu hình. Hai người có thể dùng cùng họ giao diện, nhưng đầu ra và quyền cần thiết khác nhau.

| Công việc | Đầu ra điển hình | Câu hỏi kiểm chứng |
|---|---|---|
| Xem giao dịch | Dữ liệu và trạng thái hiện có | Đã chọn đúng chứng từ, phạm vi và thời điểm chưa? |
| Ghi nhận nghiệp vụ | Chứng từ hoặc thay đổi trạng thái nghiệp vụ | Có đúng tham chiếu, số lượng, giá trị và đối tượng không? |
| Quản lý dữ liệu chủ | Thuộc tính của đối tượng dùng lặp lại | Thuộc tính có đúng và có hiệu lực ở phạm vi cần dùng không? |
| Cấu hình | Quy tắc hoặc thiết lập chi phối hành vi | Quy tắc tác động những quy trình nào và đã kiểm thử ra sao? |

Việc có nút Save không giúp phân biệt các loại này. Phải xem đối tượng đang được thay đổi và ý nghĩa của kết quả.

## 3. Fiori, launchpad và ứng dụng bên trong

### 3.1. Launchpad là điểm truy cập

SAP Fiori launchpad tổ chức các điểm mở ứng dụng theo công việc và vai trò. Người dùng có thể thấy các không gian và trang, gọi là spaces và pages, cùng các ô hoặc liên kết ứng dụng.

Launchpad không đồng nghĩa với một ứng dụng nghiệp vụ đơn lẻ. Mở từ cùng một trang có thể dẫn đến ứng dụng có công nghệ, phạm vi chức năng hoặc luồng thao tác khác nhau.

### 3.2. Có thể mở giao dịch cổ điển trong launchpad

SAP GUI for HTML đưa các ứng dụng dạng màn hình giao dịch cổ điển vào trình duyệt. Do đó, một ứng dụng mở từ launchpad vẫn có thể là giao dịch loại này. [SAP Help — Working with SAP GUI for HTML](https://help.sap.com/docs/ABAP_PLATFORM_NEW/a7b390faab1140c087b8926571e942b7/c9e1d59be313411ca53fd6ce0ee8b133.html?locale=en-US).

Không nên chỉ nhìn màu sắc hoặc việc ứng dụng có ô mở để xác định công nghệ. Khi cần viết hướng dẫn hoặc điều tra lỗi, kiểm tra thông tin ứng dụng, loại ứng dụng, release và tài liệu áp dụng.

| Khái niệm | Cách hiểu phục vụ công việc |
|---|---|
| SAP Fiori | Cách tổ chức trải nghiệm và ứng dụng theo nhiệm vụ người dùng |
| SAP Fiori launchpad | Điểm truy cập và điều hướng đến ứng dụng |
| Ứng dụng theo trải nghiệm Fiori | Ứng dụng phục vụ một hoặc nhiều nhiệm vụ với thiết kế và chức năng cụ thể |
| SAP GUI for HTML trong launchpad | Giao dịch cổ điển được trình bày qua trình duyệt |
| App ID | Mã định danh ứng dụng trong tài liệu hoặc danh mục; không mặc định là t-code có thể nhập tại mọi nơi |

### 3.3. Quyền truy cập khác bố cục hiển thị

Business catalog liên quan tập ứng dụng được gán qua vai trò; spaces và pages tổ chức cách chúng được trình bày trên launchpad. Có quyền với ứng dụng và nhìn thấy ứng dụng trên một trang là hai vấn đề cần kiểm tra riêng. [SAP Learning — Customizing Launchpad Spaces and Pages](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/customizing-the-sap-fiori-launchpad-to-align-with-customized-business-roles_ce6ab621-c09a-4152-8728-f3eae482c977).

Trong một hệ thống cụ thể, khả năng thực hiện nghiệp vụ còn phụ thuộc các quyền và giới hạn liên quan. Một ô xuất hiện không tự chứng minh người dùng được ghi nhận mọi loại giao dịch hoặc mọi đơn vị tổ chức.

Ví dụ, người dùng có thể mở ứng dụng nhận hàng nhưng không được sử dụng một loại nghiệp vụ nhất định. Functional cần phối hợp nhóm phân quyền để xác nhận nhiệm vụ và phạm vi, thay vì chỉ yêu cầu thêm ô ứng dụng.

### 3.4. Cá nhân hóa không phải cấu hình nghiệp vụ

Người dùng đổi thứ tự cột, bộ lọc hoặc cách trình bày đang điều chỉnh trải nghiệm sử dụng. Việc đó khác thay đổi quy tắc xác định tài khoản, dung sai hoặc điều kiện kiểm soát giao dịch.

Cần phân biệt:

- Thiết lập cá nhân phục vụ một người hoặc một cách xem.
- Quản lý bố cục launchpad cho một nhóm vai trò.
- Điều chỉnh hoặc mở rộng giao diện theo khả năng sản phẩm.
- Cấu hình nghiệp vụ làm thay đổi cách hệ thống xử lý.

Ví dụ, ẩn một cột khỏi bảng không chứng minh dữ liệu tương ứng không còn được xử lý. Một trường không thấy trên một bố cục cũng chưa chứng minh hệ thống không có trường hoặc không cần giá trị đó.

## 4. Công cụ cấu hình được chọn theo môi trường

### 4.1. IMG và SPRO trong môi trường phù hợp

Implementation Guide, hay IMG, tổ chức các hoạt động customizing theo cấu trúc. Trong những hệ thống áp dụng mô hình này, có thể truy cập SAP Reference IMG qua transaction SPRO. [SAP Learning — Customizing and Customizing Projects](https://learning.sap.com/courses/technical-implementation-and-operation-ii-of-sap-s-4hana-and-sap-business-suite/customizing-and-customizing-projects-1).

IMG là nơi định hướng đến hoạt động cấu hình, còn SAP GUI là giao diện có thể được dùng để thao tác. Không nên coi “SAP GUI” là tên một công cụ cấu hình duy nhất, hoặc cho rằng mọi chức năng mở bằng t-code đều là customizing.

Đối với Private Edition hoặc on-premise, cần tra đúng hướng dẫn của release, phạm vi và đối tượng cấu hình. Sự hiện diện của một nút hoặc đường dẫn không thay cho việc xác nhận thiết lập được phép thay đổi và có đủ phụ thuộc.

### 4.2. CBC và hoạt động cấu hình của Public Edition

SAP Central Business Configuration, gọi là CBC, hỗ trợ xác định phạm vi, thiết lập tổ chức và cấu hình Public Edition. Với landscape ba hệ thống, cần dùng hướng dẫn cho mô hình cấu hình tương ứng. [SAP Help — Configuration with CBC](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/e46f235a89ec40c6a1b54a712e955d41.html?locale=en-US&state=PRODUCTION&version=2608.500).

Có thể có điểm vào hoạt động cấu hình qua CBC và Implementation Activities; tài liệu cho mô hình khác có thể đề cập Manage Your Solution. Cần xác nhận môi trường trước khi áp dụng đường dẫn. [SAP Learning — Applying Configurations](https://learning.sap.com/courses/introducing-sourcing-and-procurement-and-organizational-structure/applying-configurations-to-sap-s-4hana-cloud-public-edition-system_afa2b171-7807-4442-86a3-15b29b184ba3).

Không thực hiện một đường dẫn IMG từ tài liệu hệ thống khác rồi mặc định đó là cách chuẩn của Public Edition. Trước hết, xác định hoạt động cấu hình được cung cấp trong đúng phạm vi giải pháp.

### 4.3. Bảng định hướng chọn điểm vào

| Việc cần làm | Điểm vào có thể phù hợp | Điều phải xác nhận |
|---|---|---|
| Ghi nhận hoặc xem giao dịch | Ứng dụng nghiệp vụ trong launchpad hoặc giao dịch GUI được hỗ trợ | Loại nghiệp vụ, chức năng có sẵn, quyền và dữ liệu |
| Xem báo cáo, đối chiếu | Ứng dụng phân tích hoặc báo cáo phù hợp | Nguồn dữ liệu, bộ lọc, phạm vi và thời điểm |
| Duy trì dữ liệu chủ | Ứng dụng hoặc giao dịch quản lý đối tượng | Chủ dữ liệu, miền thuộc tính, phạm vi tổ chức và hiệu lực |
| Customizing trong môi trường dùng IMG | Hoạt động IMG theo tài liệu release | Phụ thuộc, môi trường thay đổi và cách chuyển |
| Cấu hình Public Edition | CBC và hoạt động cấu hình theo landscape | Workspace, phạm vi, hệ thống đích, giai đoạn và quyền |
| Tổ chức trang launchpad | Công cụ quản lý nội dung và bố cục thích hợp | Vai trò, catalog, spaces/pages và trách nhiệm quản trị |
| Bổ sung trường hoặc logic | Công cụ mở rộng được sản phẩm hỗ trợ | Điểm mở rộng, đối tượng, quyền và tác động |

Đây là bản đồ lựa chọn, không phải danh sách ứng dụng áp dụng nguyên vẹn cho mọi hệ thống. Một hoạt động cấu hình có thể được mở qua trình duyệt; hình thức truy cập không quyết định bản chất công việc.

## 5. Quy trình nhận diện trước khi thao tác

### Bước 1: Nêu mục tiêu và đối tượng

Viết một câu cụ thể: “Ghi nhận nhận 25 đơn vị vật tư theo đơn mua thử nghiệm” hoặc “Thiết lập quy tắc kiểm soát một trường theo thiết kế đã duyệt”. Nếu chưa biết đang thay đổi chứng từ, dữ liệu chủ hay quy tắc, chưa đủ cơ sở chọn công cụ.

### Bước 2: Xác nhận ngữ cảnh hệ thống

Cần xác định tên hệ thống hoặc môi trường, edition, release và client hoặc tenant liên quan. Kiểm tra vai trò đang dùng và ngôn ngữ hiển thị. Giao diện giống nhau không chứng minh đang truy cập cùng môi trường.

### Bước 3: Chọn ứng dụng hoặc hoạt động được hỗ trợ

Dùng tài liệu áp dụng cho hệ thống. Với ứng dụng trong launchpad, có thể tra SAP Fiori Apps Reference Library để kiểm tra App ID, loại ứng dụng, deployment được hỗ trợ, release, vai trò và tài liệu sử dụng. [SAP Learning — Navigating the Fiori Launchpad](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-private-edition/navigating-the-sap-fiori-launchpad_dfb26034-4672-4530-bfb1-e4cf9859c9e4).

Cần tìm theo nhiệm vụ và kiểm tra chức năng, không chỉ chọn ứng dụng có tên gần giống. Một ứng dụng nhận hàng chuyên biệt có thể không bao phủ toàn bộ nghiệp vụ của một điểm vào biến động hàng hóa tổng quát.

### Bước 4: Kiểm tra dữ liệu và chế độ

Xác nhận đang ở chế độ xem hay thay đổi; đúng tham chiếu, đối tượng tổ chức, ngày, đơn vị tính và bộ lọc. Với ứng dụng có nháp hoặc bước lưu trung gian, cần phân biệt trạng thái đó với ghi nhận nghiệp vụ hoàn tất theo tài liệu của ứng dụng.

Cần lưu ý định dạng ngày và số theo ngôn ngữ hoặc thiết lập người dùng. Thay vì chỉ ghi “nhập 1.000”, hướng dẫn học tập nên nêu rõ ý nghĩa là một nghìn hay một đơn vị có phần thập phân.

### Bước 5: Xác minh sau thao tác

Giữ tham chiếu chứng từ hoặc kết quả được tạo, kiểm tra trạng thái và đọc dữ liệu liên quan. Khi nghiệp vụ có tác động kế toán, đối chiếu chứng từ kế toán hoặc giá trị liên quan theo thiết kế.

Không chỉ dùng việc hộp thoại đóng hoặc ứng dụng quay lại trang chính làm bằng chứng thành công.

## 6. Ví dụ thực hành: nhận hàng qua hai điểm vào

### 6.1. Điều kiện và phạm vi

Giả sử hệ thống học tập hỗ trợ một điểm vào nghiệp vụ biến động hàng hóa dạng GUI và ứng dụng **Post Goods Receipt for Purchasing Document**, App ID **F0843**. SAP mô tả ứng dụng F0843 phục vụ nhận hàng tham chiếu chứng từ mua; khả năng và giới hạn chi tiết phải được đọc theo phiên bản. [SAP Help — Post Goods Receipt for Purchasing Document](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/9ddf815494758c4ce10000000a4450e5.html?locale=en-US).

Không mặc định hệ thống của người học có cả hai điểm vào hoặc có mọi chức năng giống nhau. Nếu chỉ có một điểm vào, vẫn có thể phân tích bài bằng cách đối chiếu tài liệu và kết quả nghiệp vụ.

Dùng **hai bộ dữ liệu độc lập**, với hai vật tư khác nhau để tránh cộng dồn khi so sánh:

| Dữ kiện | Ca GUI | Ca ứng dụng Fiori |
|---|---|---|
| Vật tư thử nghiệm | M-GUI | M-FIORI |
| Đơn mua | PO-GUI | PO-FIORI |
| Tồn đầu của từng vật tư | 80 đơn vị | 80 đơn vị |
| Số lượng nhận | 25 đơn vị | 25 đơn vị |
| Đơn giá dùng trong ví dụ | 200.000 VND/đơn vị | 200.000 VND/đơn vị |
| Giả định | Nhận có định giá vào tồn kho; không thuế, không phí phụ và không chênh lệch giá | Cùng giả định |

Các mã trong bảng chỉ là nhãn học tập. Khi thực hành, dùng dữ liệu đã được chuẩn bị trong môi trường học tập hoặc kiểm thử.

### 6.2. Thực hiện theo ý nghĩa nghiệp vụ

Với ca GUI, mở điểm vào được hỗ trợ, chọn đúng nghiệp vụ nhận hàng và tham chiếu PO-GUI. Với ca Fiori, mở ứng dụng phù hợp và chọn PO-FIORI. Tên nút và bố cục khác nhau không làm thay đổi yêu cầu cần kiểm tra:

1. Đúng đơn mua và dòng hàng.
2. Đúng vật tư, đơn vị tổ chức và nơi nhận.
3. Số lượng 25 đơn vị theo đúng đơn vị tính.
4. Ngày ghi nhận phù hợp điều kiện bài.
5. Các trường bắt buộc và điều kiện của giao dịch đã đủ.
6. Thực hiện bước ghi nhận cuối cùng theo ứng dụng.
7. Lưu tham chiếu và đối chiếu kết quả.

Mỗi đơn mua chỉ được ghi nhận một lần cho lượng hàng của ca tương ứng. Mở cùng giao dịch bằng giao diện khác không tạo một bộ dữ liệu độc lập; ghi thêm lần nữa sẽ là một nghiệp vụ bổ sung nếu hệ thống chấp nhận.

### 6.3. Kết quả kỳ vọng cho từng ca

```text
Giá trị nhận của mỗi ca = 25 × 200.000 = 5.000.000 VND
Tồn cuối M-GUI = 80 + 25 = 105 đơn vị
Tồn cuối M-FIORI = 80 + 25 = 105 đơn vị
```

Theo giả định, nhận hàng làm tăng tồn kho và giá trị 5.000.000 VND cho từng vật tư. Bút toán khái quát cho từng ca là Nợ tồn kho, Có tài khoản trung gian nhận hàng/hóa đơn với cùng giá trị. Tên và mã tài khoản thực tế theo cấu hình; không áp dụng giả định này cho mọi loại nhận hàng.

| Bằng chứng | Cách so sánh |
|---|---|
| Chứng từ vật tư | Mỗi ca có đúng tham chiếu, dòng vật tư và lượng 25 |
| Tồn kho | Từng vật tư tăng từ 80 lên 105 trong phạm vi được chọn |
| Giá trị và kế toán | Mỗi ca có ảnh hưởng 5.000.000 VND theo giả định |
| Lịch sử đơn mua | Lần nhận được nối với đúng đơn mua tương ứng |
| Quyền và trạng thái | Người thực hiện đủ quyền; trạng thái sau ghi nhận phù hợp |

Không yêu cầu hai ca có cùng số chứng từ hoặc cùng số bước. Cần so sánh ý nghĩa nghiệp vụ và dữ liệu đầu ra. Nếu kết quả khác nhau, kiểm tra dữ liệu, thiết lập và phạm vi chức năng trước khi quy nguyên nhân cho giao diện.

### 6.4. Kiểm thử một ngoại lệ có ý nghĩa

Có thể dùng một ca riêng với đơn mua hoặc dữ liệu chưa đủ điều kiện, chẳng hạn thiếu giá trị bắt buộc hoặc người dùng thiếu quyền cho phạm vi cần dùng. Kết quả mong đợi phải lấy từ quy tắc và khả năng ứng dụng đã xác nhận.

Mục tiêu là xem thông báo có giúp nhận diện nguyên nhân, người dùng có biết cần xử lý ở đâu và hệ thống có tránh ghi nhận sai hay không. Không chỉ kiểm tra hai giao diện có cùng câu thông báo.

## 7. Phân loại vấn đề khi “không thấy” hoặc “không chạy được”

| Hiện tượng | Hướng kiểm tra | Nhóm cần phối hợp |
|---|---|---|
| Không thấy ô ứng dụng trên trang | Kiểm tra bố cục, space/page, catalog, vai trò và cách tìm ứng dụng được hỗ trợ | Quản trị launchpad, phân quyền |
| Có ô nhưng không mở được | Kiểm tra điều hướng, kết nối, quyền và trạng thái dịch vụ theo kiến trúc | Quản trị ứng dụng, kỹ thuật, phân quyền |
| Mở được nhưng không có loại nghiệp vụ cần dùng | Kiểm tra phạm vi chức năng và quyền của ứng dụng | Functional, phân quyền |
| Không tìm được chứng từ | Kiểm tra hệ thống, đơn vị tổ chức, bộ lọc, ngày, trạng thái và quyền | Functional, người dùng, phân quyền khi cần |
| GUI thao tác được nhưng ứng dụng khác không có chức năng tương ứng | Kiểm tra tài liệu và giới hạn của từng điểm vào | Functional, đầu mối giải pháp |
| Cùng bước nhưng kết quả khác | Đối chiếu dữ liệu đầu vào, mặc định, cấu hình, quyền và logic bổ sung | Functional cùng nhóm chuyên môn liên quan |
| Không sửa được hoạt động cấu hình | Kiểm tra môi trường, chế độ, quyền, giai đoạn và cơ chế thay đổi | Functional, vận hành, quản lý thay đổi |
| Đã lưu nhưng chưa có tác động mong đợi | Phân biệt lưu nháp, lưu dữ liệu và ghi nhận nghiệp vụ; kiểm tra trạng thái thực tế | Functional, người dùng, kỹ thuật nếu có bất thường |

Đây là hướng điều tra, không phải bằng chứng kết luận. Không nên thêm quyền rộng hoặc đổi cấu hình chỉ để làm mất thông báo trước khi hiểu nguyên nhân.

### Ví dụ điều tra không thấy đơn mua trong ứng dụng nhận hàng

Nếu người dùng xem được đơn mua ở một ứng dụng nhưng không chọn được trong ứng dụng nhận hàng, cần kiểm tra đơn mua và dòng hàng có thuộc phạm vi được ứng dụng hỗ trợ không, trạng thái còn cho phép nhận không và người dùng có quyền phù hợp không.

Tài liệu F0843 nêu những điều kiện có thể khiến dòng hoặc chứng từ mua không được hiển thị. Do đó, “không thấy trong danh sách” không đồng nghĩa “đơn mua đã mất”. Cần dùng tài liệu của release và dữ liệu thực tế để xác định điều kiện cụ thể.

## 8. Ghi hướng dẫn có thể dùng lại giữa các giao diện

Một hướng dẫn chỉ gồm ảnh và vị trí nút dễ mất giá trị khi bố cục đổi. Hướng dẫn tốt cần tách ý nghĩa nghiệp vụ khỏi chi tiết thao tác.

### 8.1. Phần thông tin chung

```text
Mục tiêu:
Điều kiện nghiệp vụ trước khi thực hiện:
Sản phẩm, edition và release áp dụng:
Môi trường, client hoặc tenant:
Ứng dụng hoặc transaction, kèm App ID nếu có:
Vai trò và phạm vi tổ chức:
Dữ liệu thử nghiệm hoặc nguồn tham chiếu:
Kết quả mong đợi:
```

### 8.2. Phần thao tác và đối chiếu

Với mỗi bước, ghi hành động, dữ liệu, lý do nghiệp vụ và dấu hiệu hoàn tất. Nếu có hai giao diện, có thể đặt các cách thao tác cạnh nhau nhưng giữ cùng tiêu chí kiểm tra.

| Bước nghiệp vụ | Hướng dẫn thao tác | Bằng chứng |
|---|---|---|
| Chọn giao dịch nguồn | Chọn hoặc nhập tham chiếu tại ứng dụng tương ứng | Đúng chứng từ và dòng |
| Xác nhận nội dung | Kiểm tra số lượng, đơn vị, ngày và phạm vi | Dữ liệu trước ghi nhận |
| Ghi nhận | Dùng hành động cuối theo tài liệu ứng dụng | Thông báo và tham chiếu được tạo |
| Đối chiếu | Mở dữ liệu hoặc báo cáo liên quan | Trạng thái, số lượng, giá trị và chứng từ kế toán nếu có |

Nếu chỉ một giao diện hỗ trợ một nhánh, ghi rõ giới hạn đó. Không mô tả nhánh chưa được hỗ trợ bằng cách đổi tên nút trong tài liệu giao diện khác.

### 8.3. Với tài liệu cấu hình

Cần bổ sung mã yêu cầu, quy tắc cần đạt, đối tượng cấu hình, phạm vi tác động, giá trị trước và sau, môi trường sửa, cách chuyển và kiểm thử liên quan. Một ảnh màn hình cấu hình không đủ giải thích vì sao chọn giá trị đó.

Đặc biệt, phải phân biệt cấu hình nghiệp vụ với cấu hình bố cục launchpad. Đổi vị trí ô ứng dụng không chứng minh một quy tắc nghiệp vụ đã được thay đổi.

## 9. Bài tập phân loại thao tác

### Đề bài

Hãy phân loại năm yêu cầu sau và nêu thông tin cần kiểm tra trước khi làm:

1. Thủ kho muốn nhận hàng theo đơn mua.
2. Một người dùng không thấy ứng dụng trên trang launchpad, trong khi đồng nghiệp cùng công việc nhìn thấy.
3. Functional cần đổi quy tắc kiểm soát một trường cho một nghiệp vụ.
4. Người dùng muốn hiện thêm cột trên bảng kết quả của mình.
5. Kế toán thấy số liệu trên hai báo cáo khác nhau và cho rằng “Fiori tính khác SAP GUI”.

Tiếp theo, xử lý tình huống:

Hệ thống học tập đã có một lần nhận 25 đơn vị theo PO-X. Người học mở một điểm vào khác và muốn “chạy lại để so sánh giao diện”. Chưa biết hệ thống còn cho nhận thêm hay không. Nêu cách so sánh hợp lý và bằng chứng cần kiểm tra.

### Gợi ý tự đối chiếu

**Yêu cầu 1:** Đây là ghi nhận nghiệp vụ. Chọn ứng dụng hoặc giao dịch nhận hàng được hỗ trợ, kiểm tra đơn mua, số lượng, quyền, môi trường và kết quả sau ghi nhận. Không vào công cụ cấu hình chỉ để tạo chứng từ.

**Yêu cầu 2:** Bắt đầu từ quyền, catalog và bố cục hiển thị, đồng thời xác nhận hai người có cùng môi trường và phạm vi được phép hay không. Việc cùng công việc không chứng minh mọi quyền và giới hạn đều giống nhau. Phối hợp nhóm phân quyền và quản trị launchpad.

**Yêu cầu 3:** Cần xác định đây là quy tắc nghiệp vụ, kiểm soát riêng của điểm vào, dữ liệu chủ hay yêu cầu giao diện. Sau đó tra hoạt động được hỗ trợ trên đúng edition, release và môi trường. Nếu là cấu hình, ghi phạm vi tác động và kiểm thử hồi quy phù hợp.

**Yêu cầu 4:** Có thể thuộc cá nhân hóa bảng nếu ứng dụng cung cấp khả năng đó. Việc hiện cột thường không đồng nghĩa đổi dữ liệu gốc hoặc quy tắc xử lý; vẫn cần xác nhận loại thiết lập và phạm vi áp dụng.

**Yêu cầu 5:** Trước hết so hệ thống, nguồn dữ liệu, đối tượng tổ chức, ngày, trạng thái, đơn vị, tiền tệ và bộ lọc. Kiểm tra hai báo cáo có cùng định nghĩa chỉ tiêu hay không. Chưa đủ căn cứ quy khác biệt cho giao diện.

**Tình huống PO-X:** Lần nhận đã thực hiện là một nghiệp vụ thật trong dữ liệu học tập. Không coi việc mở điểm vào khác là khởi tạo lại tình huống. Có thể xem lại chứng từ từ các điểm vào, hoặc dùng hai bộ dữ liệu thử nghiệm độc lập và cùng điều kiện. Nếu cần đưa dữ liệu về trạng thái trước, phải dùng cách xử lý được thiết kế cho môi trường học tập, có đối chiếu tác động; không mặc định đóng màn hình hoặc đổi ứng dụng sẽ đặt lại dữ liệu.

## 10. Tiêu chí sử dụng công cụ đúng trong công việc functional

Một thao tác được mô tả đủ rõ khi người khác biết mục tiêu nghiệp vụ, điểm vào, môi trường, vai trò, dữ liệu và kết quả cần kiểm tra. Một thay đổi được giải thích đủ rõ khi phân biệt được tác động lên giao diện, dữ liệu hay quy tắc xử lý.

Khi đó, SAP GUI, Fiori và công cụ cấu hình trở thành các phương tiện phù hợp cho từng công việc. Functional có thể chuyển từ cách nhìn “đã bấm đúng màn hình” sang bằng chứng rằng quy trình, chứng từ và số liệu xuyên phân hệ đã được thực hiện đúng.
