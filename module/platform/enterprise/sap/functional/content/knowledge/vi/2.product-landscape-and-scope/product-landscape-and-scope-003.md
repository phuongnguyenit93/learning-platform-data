# Kiểm tra phiên bản, phạm vi chức năng được kích hoạt và tài liệu đúng môi trường

Một hướng dẫn có thể đúng về SAP nhưng không áp dụng cho môi trường bạn đang làm. Hướng dẫn đó có thể dành cho sản phẩm khác, phiên bản mới hơn, lựa chọn triển khai khác hoặc một chức năng chưa được đưa vào phạm vi dự án. Nếu bỏ qua những khác biệt này, functional dễ tìm sai màn hình, đề xuất sai cấu hình hoặc kết luận nhầm một giới hạn phạm vi là lỗi hệ thống.

Trước khi cấu hình hoặc điều tra một sai lệch, cần xác nhận ba điều: **đang làm trên hệ thống nào, chức năng nào thực sự có hiệu lực tại đó và tài liệu nào mô tả đúng điều kiện này**. Việc xác nhận phải có bằng chứng để người khác có thể kiểm tra lại, đặc biệt khi quy trình đi qua mua hàng, bán hàng, sản xuất, logistics, tài chính và kiểm soát chi phí.

Bài học đưa ra một phương pháp kiểm tra dùng được cho nhiều môi trường. Những đường dẫn màn hình hoặc công cụ được nêu chỉ áp dụng trong bối cảnh tương ứng; không dùng một thao tác chung để suy ra trạng thái của tất cả sản phẩm SAP.

## 1. Đừng gộp mọi khác biệt vào chữ “phiên bản”

Trong trao đổi dự án, người dùng có thể nói “hai bên cùng phiên bản”, nhưng chỉ đang nhìn một dòng thông tin. Cần phân biệt các lớp sau:

| Lớp thông tin | Câu hỏi | Vì sao cần biết |
|---|---|---|
| Sản phẩm | Business One, S/4HANA hay một ứng dụng khác? | Xác định đúng mô hình nghiệp vụ và tài liệu |
| Edition/lựa chọn triển khai | Public Edition, Private Edition hoặc phương án khác phù hợp sản phẩm? | Phạm vi và cách cấu hình có thể khác |
| Mức phát hành | Release, feature package, support package hoặc patch nào? | Chức năng, sửa lỗi và điều kiện sử dụng có thể phụ thuộc mức này |
| Thành phần liên quan | Front end, back end, add-on và thành phần tích hợp nào? | Một ứng dụng có thể phụ thuộc nhiều thành phần |
| Hệ thống và môi trường | Development, test, production hay starter/demo? | Chức năng nhìn thấy ở một nơi chưa chứng minh có ở nơi khác |
| Phạm vi cấu hình | Tổ chức, quốc gia, quy trình và dữ liệu nào đã được thiết lập? | Cùng mức phần mềm vẫn có thể xử lý khác nhau |
| Quyền và ngữ cảnh người dùng | Người dùng nào, vai trò nào, phạm vi dữ liệu nào? | Không thấy chức năng có thể do quyền hoặc nội dung truy cập |

Không suy tên sản phẩm từ giao diện, logo, tên đường dẫn hoặc việc sử dụng một công nghệ dữ liệu. Cũng không dùng phiên bản giao diện để thay cho mức phát hành của back end xử lý nghiệp vụ.

Ví dụ, hai người cùng mở một launchpad có giao diện tương tự nhưng đang truy cập các môi trường khác nhau hoặc có vai trò khác nhau. Hiện tượng “người A thấy ứng dụng, người B không thấy” chưa đủ để kết luận thiếu chức năng sản phẩm.

## 2. Tạo hồ sơ nhận diện môi trường tối thiểu

Trước khi đọc tài liệu hướng dẫn sâu, ghi một hồ sơ ngắn cho môi trường mục tiêu.

```text
Mục đích kiểm tra:
Tên sản phẩm và edition/lựa chọn triển khai:
Định danh hệ thống/môi trường:
Client, tenant hoặc cơ sở dữ liệu công ty nếu có liên quan:
Release và mức cập nhật:
Thành phần/add-on liên quan:
Phạm vi tổ chức và quốc gia:
Quy trình/ứng dụng đang kiểm tra:
Người dùng hoặc vai trò kiểm tra:
Thời điểm thu thập bằng chứng:
Nguồn xác nhận và người phụ trách:
Các điểm chưa xác nhận:
```

Thông tin nhận diện cần đủ để phân biệt nơi kiểm tra, nhưng không cần đưa mật khẩu, token hoặc dữ liệu truy cập bí mật vào hồ sơ. Với tài liệu chia sẻ rộng, dùng định danh được phép công bố thay cho thông tin kết nối nội bộ không cần thiết.

### 2.1. Phân biệt client, tenant và cơ sở dữ liệu công ty

Không dùng các khái niệm này thay thế nhau. Chúng thuộc các mô hình tổ chức hệ thống khác nhau. Chỉ ghi trường nào có ý nghĩa trong môi trường đang dùng.

Điểm quan trọng về nghiệp vụ là: bạn đã kiểm tra đúng tập cấu hình và dữ liệu chưa? Trong một số kiến trúc, thông tin phần mềm ở cấp hệ thống không đủ chứng minh cấu hình theo client, tenant hoặc công ty đang làm việc đã đúng.

### 2.2. Đánh dấu trạng thái bằng chứng

Có thể dùng ba trạng thái đơn giản:

- **Đã xác nhận:** có thông tin hệ thống, bản xuất được kiểm soát hoặc xác nhận có nguồn rõ ràng.
- **Chưa xác nhận:** đang suy đoán hoặc chỉ được nghe mô tả.
- **Không áp dụng:** có lý do cụ thể cho việc không cần trường đó.

Không ghi “không áp dụng” chỉ vì chưa tìm được thông tin. Đây là hai trạng thái khác nhau và có hành động tiếp theo khác nhau.

## 3. Lấy bằng chứng phiên bản theo đúng loại hệ thống

### 3.1. S/4HANA trong môi trường có SAP GUI phù hợp

Tài liệu đào tạo SAP hướng dẫn xem sản phẩm đã cài qua **System → Status → chi tiết dữ liệu hệ thống → Installed Product Versions** trong bối cảnh hệ thống S/4HANA sử dụng SAP GUI. Cần ghi cả sản phẩm và mức phát hành/stack có liên quan, không chỉ một thành phần nền tảng. [Nguồn: SAP Learning — kiểm tra product versions](https://learning.sap.com/courses/technical-implementation-and-operation-i-of-sap-s-4hana-and-sap-business-suite/understanding-implementation-planning-1).

Tên nút và bố cục có thể khác theo giao diện. Nếu không có quyền hoặc không xem được đủ thông tin, đề nghị người quản trị cung cấp bằng chứng cài đặt phù hợp. Không lấy một đường dẫn thao tác dành cho SAP GUI làm hướng dẫn chung cho môi trường cloud không có cùng giao diện hoặc mô hình quản trị.

Khi vấn đề liên quan đến ứng dụng Fiori, có thể cần thêm phiên bản/thành phần front end và back end tương ứng. Việc nền tảng kỹ thuật có một mức phát hành cụ thể không tự chứng minh ứng dụng nghiệp vụ cần dùng đã đủ điều kiện.

### 3.2. S/4HANA Cloud Public Edition

Sử dụng thông tin hệ thống và quản trị được cung cấp cho môi trường cloud đó để xác nhận release, định danh môi trường và trạng thái triển khai. Đồng thời kiểm tra phạm vi quy trình đã được xác định và triển khai vào đích tương ứng.

Tài liệu SAP mô tả hoạt động đánh giá, xác định và kích hoạt phạm vi trong quá trình triển khai Public Edition. Vì vậy, việc một quy trình có trong danh mục sản phẩm chưa chứng minh quy trình đó đã có hiệu lực trong môi trường dự án. [Nguồn: khởi tạo và kích hoạt phạm vi Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/f77dde055ecb4541b57787d362c46a36/2962fce53eef47b4b3a8e6c945adafbe.html?locale=en-US&state=PRODUCTION&version=1.0).

Công cụ cấu hình và cấu trúc landscape áp dụng phải được xác nhận theo dự án. Không tự dùng đường dẫn hoặc cách kích hoạt dành cho một mô hình triển khai khác.

### 3.3. SAP Business One

Ghi đầy đủ mức phát hành và cập nhật được môi trường cung cấp, nền tảng cơ sở dữ liệu liên quan, cơ sở dữ liệu công ty đang đăng nhập, bản địa hóa, thành phần bổ sung và loại giao diện đang sử dụng nếu chúng ảnh hưởng vấn đề.

SAP Help Portal tách trang sản phẩm Business One chạy Microsoft SQL Server với Business One, version for SAP HANA, đồng thời có nội dung trợ giúp, tính năng mới và phần bổ sung theo sản phẩm. Chọn đúng nhánh tài liệu trước khi tra cứu chi tiết. [Nguồn: SAP Business One trên SAP Help Portal](https://help.sap.com/docs/SAP_BUSINESS_ONE?locale=en-US&task=whats_new_task).

Không chỉ ghi “Business One 10.0” rồi bỏ qua các mức cập nhật hoặc thành phần cần thiết để giải thích khác biệt. Với một tính năng giao diện, cần xác nhận đang dùng ứng dụng khách nào và tính năng được tài liệu mô tả cho giao diện đó.

### 3.4. Ứng dụng vệ tinh và lớp tích hợp

Nếu quy trình dùng WMS, MES, cổng giao dịch hoặc thành phần tích hợp, lập hồ sơ cho những thành phần liên quan đến sự kiện đang điều tra. Một luồng có thể phụ thuộc:

- Phiên bản nguồn và đích.
- Phiên bản giao diện hoặc cấu trúc thông điệp.
- Nội dung ánh xạ đang triển khai.
- Quy tắc kích hoạt và cấu hình kết nối trong đúng môi trường.

Không cần ghi mọi thành phần kỹ thuật của doanh nghiệp. Chọn những thành phần có thể làm thay đổi đầu vào, hành vi hoặc kết quả của ca kiểm tra.

## 4. Kiểm tra chức năng qua nhiều điều kiện riêng biệt

Một chức năng sử dụng được thường đòi hỏi nhiều điều kiện cùng đúng. Hãy kiểm tra riêng từng điều kiện thay vì gọi chung là “đã kích hoạt”.

| Điều kiện | Câu hỏi kiểm chứng | Bằng chứng điển hình |
|---|---|---|
| Khả năng ở mức sản phẩm | Đúng sản phẩm/phiên bản có chức năng này không? | Tài liệu chức năng và điều kiện phát hành |
| Quyền sử dụng | Thành phần này có thuộc quyền sử dụng của doanh nghiệp không? | Hồ sơ thương mại hoặc xác nhận của người có trách nhiệm |
| Phạm vi dự án | Chức năng có thuộc phạm vi đã thống nhất không? | Tài liệu phạm vi, thiết kế và quyết định |
| Thiết lập môi trường | Nội dung/quy trình và các điều kiện kỹ thuật đã có ở môi trường đích chưa? | Trạng thái triển khai, cấu hình và xác nhận môi trường |
| Quyền và dữ liệu | Người kiểm tra có quyền và dữ liệu phù hợp không? | Vai trò, giới hạn tổ chức, dữ liệu chủ và giao dịch |
| Hành vi thực tế | Quy trình có tạo đúng trạng thái, chứng từ, lượng và giá trị không? | Ca kiểm thử cùng bằng chứng kết quả |

Các điều kiện không nhất thiết được kiểm theo một thứ tự cứng. Tuy nhiên, không thể dùng bằng chứng của điều kiện này thay cho điều kiện khác.

Ví dụ, Feature Scope Description mô tả khả năng của một sản phẩm, nhưng tài liệu SAP cũng nêu có những tính năng có thể cần giấy phép riêng. Không xem mục có trong tài liệu là xác nhận quyền sử dụng của một doanh nghiệp cụ thể. [Nguồn: Feature Scope Description SAP S/4HANA 2025, phần giới thiệu và licenses](https://help.sap.com/doc/e2048712f0ab45e791e6d15ba5e20c68/2025/en-US/FSD_OP2025_latest.pdf).

## 5. Phân biệt phạm vi đã chọn, đã triển khai và dùng được

Ba trạng thái này thường bị nhầm:

1. Quy trình đã được chọn trong thiết kế hoặc công cụ xác định phạm vi.
2. Nội dung liên quan đã được triển khai thành công vào môi trường đích.
3. Người dùng có thể thực hiện đúng quy trình với dữ liệu và quyền phù hợp.

Một quyết định chọn phạm vi chưa chứng minh bước triển khai đã hoàn tất. Một triển khai hoàn tất cũng chưa chứng minh dữ liệu tổ chức, dữ liệu chủ và các quy tắc chi tiết đã phù hợp nghiệp vụ.

Tương tự, một cấu hình có ở môi trường development chưa chứng minh nó đã đến test hoặc production. Hãy kiểm tra trạng thái triển khai theo đối tượng và môi trường, thay vì chỉ hỏi chung “đã chuyển chưa?”.

### 5.1. Không suy từ starter hoặc demo sang môi trường dự án

Môi trường trình diễn có thể có dữ liệu và phạm vi phục vụ khảo sát rộng hơn nhu cầu triển khai. SAP có hướng dẫn riêng về phạm vi starter system trong Public Edition; nội dung được kích hoạt tại đó không nhất thiết trùng với phạm vi doanh nghiệp chọn cho triển khai. [Nguồn: triển khai nội dung vào Public Edition starter system](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/deploying-content-in-the-sap-s-4hana-cloud-starter-system-with-sap-central-business-configuration_e857f993-d673-40d1-b4f2-8840bad28120).

Vì vậy, một video thao tác thành công trên demo chỉ là đầu mối khảo sát. Cần xác minh lại sản phẩm, release, phạm vi, dữ liệu và quyền trên môi trường mục tiêu.

### 5.2. Không kích hoạt chỉ để thử cho hiện màn hình

Xem trạng thái là thao tác kiểm tra; thay đổi trạng thái kích hoạt là một thay đổi hệ thống cần đánh giá riêng. Một số chức năng có điều kiện và hệ quả không thể hoàn nguyên bằng cách tắt lại. SAP có ví dụ business function không thể vô hiệu hóa sau kích hoạt trong một số phạm vi S/4HANA. [Nguồn: ví dụ về business function không thể đảo ngược](https://userapps.support.sap.com/sap/support/knowledge/en/3608883).

Do đó, nếu cần kích hoạt để đáp ứng yêu cầu, phải xác định đối tượng, điều kiện, tác động và cách triển khai theo quy trình thay đổi của dự án. Không dùng việc bật một tùy chọn trên môi trường đang có giao dịch làm phương pháp dò tìm nguyên nhân.

## 6. Khi không thấy ứng dụng hoặc trường dữ liệu

Không thấy ứng dụng là hiện tượng, chưa phải nguyên nhân. Có thể dùng cây kiểm tra sau:

```text
Có đúng sản phẩm, edition và mức phát hành không?
  → Chưa đúng/chưa rõ: xác nhận lại trước.
  → Đúng: chức năng hoặc ứng dụng có thuộc mức này không?
      → Không: tìm phương án phù hợp phiên bản hoặc ghi khoảng trống.
      → Có: điều kiện triển khai/phạm vi đã đáp ứng chưa?
          → Chưa: xác định phần thiếu và người xử lý.
          → Đã: kiểm tra nội dung truy cập, quyền và giới hạn dữ liệu.
              → Phù hợp: kiểm tra ngữ cảnh nghiệp vụ và điều kiện hiển thị.
```

Với Fiori, thư viện ứng dụng cho phép chọn phiên bản và xem thông tin chức năng, điều kiện front end/back end, cấu hình và vai trò/nội dung liên quan. Cần chọn đúng phiên bản trước khi dùng thông tin triển khai. [Nguồn: SAP Fiori Apps Reference Library — nội dung chi tiết](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/d1632a416c914a0bb5aac8105e4806e2.html?locale=en-US&state=PRODUCTION&version=Ship).

Không giải quyết mọi trường hợp bằng cách cấp vai trò rộng hơn. Trước hết xác định ứng dụng có phù hợp môi trường và nhu cầu công việc không; sau đó người phụ trách quyền xác nhận phạm vi cần thiết.

Một trường dữ liệu không hiện cũng có thể liên quan loại chứng từ, trạng thái, dữ liệu đầu vào hoặc thiết kế màn hình. Hãy so hai trường hợp tương đương trước khi kết luận khác biệt do phiên bản.

## 7. Chọn tài liệu đúng môi trường

### 7.1. Dùng loại tài liệu phù hợp câu hỏi

| Câu hỏi | Loại tài liệu cần ưu tiên |
|---|---|
| Chức năng có trong sản phẩm/phiên bản nào? | Feature Scope Description, trợ giúp sản phẩm và thông tin phát hành |
| Chức năng được thêm hoặc thay đổi từ khi nào? | What's New, lịch sử thay đổi hoặc thông tin phiên bản |
| Cần điều kiện triển khai gì? | Hướng dẫn triển khai/cấu hình và tài liệu ứng dụng |
| Mã lỗi hoặc hành vi bất thường đã được biết chưa? | SAP Note/KBA đúng sản phẩm, mức phát hành và triệu chứng |
| Một giao diện có hỗ trợ trường/thao tác này không? | Tài liệu API/giao diện đúng phiên bản và kịch bản |
| Dự án đã quyết định cách dùng như thế nào? | Thiết kế và quyết định được quản lý của dự án |
| Người dùng thực hiện hằng ngày ra sao? | Hướng dẫn thao tác đã điều chỉnh theo môi trường và vai trò |

Tài liệu dự án mô tả lựa chọn triển khai; tài liệu sản phẩm mô tả khả năng và điều kiện. Hai nguồn cần đối chiếu với nhau.

### 7.2. Kiểm tra bộ lọc và phần đầu tài liệu

Trước khi áp dụng hướng dẫn, kiểm tra:

- Tên sản phẩm và edition.
- Phiên bản được chọn trong tài liệu.
- Quốc gia, ngành hoặc phạm vi đặc thù nếu có.
- Loại giao diện và thành phần được đề cập.
- Điều kiện trước, giới hạn và các tài liệu liên quan.
- Ngày cập nhật cùng phiên bản tài liệu.

Ngày cập nhật mới không đồng nghĩa nội dung dành cho release mới nhất. Một tài liệu cho release cũ có thể vừa được sửa lỗi diễn đạt. Ngược lại, trang có nhãn “latest” có thể trỏ sang nội dung thay đổi theo thời gian, không cố định với môi trường của bạn.

Khi lưu tham chiếu, ghi tên tài liệu, phần cụ thể, phiên bản được chọn, URL và ngày truy cập. Nếu tài liệu có liên kết cố định theo phiên bản, ưu tiên dùng liên kết đó cho hồ sơ cần tái lập.

### 7.3. Không dùng một nguồn ngoài bối cảnh làm kết luận cuối

Bài viết cộng đồng hoặc video có thể giúp tìm hướng điều tra, nhưng cần kiểm tra bối cảnh của tác giả. Một hướng dẫn dành cho một add-on, một bản địa hóa hoặc một kiểu triển khai có thể không phù hợp môi trường khác.

Với SAP Note/KBA, đọc triệu chứng, môi trường áp dụng và điều kiện trước. Có mã lỗi giống nhau chưa chứng minh cùng nguyên nhân. Nếu chỉ xem được phần công khai, ghi rõ giới hạn và nhờ người có quyền truy cập kiểm tra nội dung còn lại; không suy ra giải pháp đầy đủ từ tiêu đề.

## 8. Tình huống: tài liệu có ứng dụng nhưng môi trường test không thấy

### 8.1. Dữ kiện đầu vào

Một functional được giao kiểm thử bước đối chiếu nhận hàng và hóa đơn. Người dùng gửi đường dẫn một ứng dụng trong tài liệu và nói: “Môi trường demo có, tại sao test lại thiếu?”.

Dữ kiện ban đầu:

- Đường dẫn tài liệu đang ở lựa chọn phiên bản mới nhất, chưa ghi lại phiên bản đã chọn.
- Môi trường demo và test là hai hệ thống khác nhau.
- Chưa xác nhận sản phẩm/edition, release và nội dung phạm vi của từng hệ thống.
- Người dùng test chỉ có vai trò thực hiện một phần quy trình.

Chưa đủ cơ sở để kết luận thiếu cấu hình, thiếu quyền hay sản phẩm không hỗ trợ.

### 8.2. Cách điều tra

**Bước 1 — Xác nhận môi trường:** lập hồ sơ cho test; ghi nguồn xác nhận. Chỉ thu thêm hồ sơ demo ở những điểm cần giải thích khác biệt.

**Bước 2 — Xác nhận tài liệu:** chọn đúng sản phẩm/edition và release của test. Kiểm tra ứng dụng còn áp dụng, có ứng dụng kế nhiệm hoặc có điều kiện triển khai riêng không.

**Bước 3 — Xác nhận phạm vi:** đối chiếu quy trình được giao với phạm vi dự án và trạng thái triển khai vào test. Không suy từ phạm vi demo.

**Bước 4 — Xác nhận điều kiện ứng dụng:** cùng người phụ trách hệ thống và quyền kiểm tra những thành phần, nội dung và vai trò có liên quan.

**Bước 5 — Kiểm tra dữ liệu:** bảo đảm có dữ liệu tổ chức, vật tư, nhà cung cấp và chứng từ đủ điều kiện cho bước đối chiếu.

**Bước 6 — Thực hiện ca kiểm thử:** kiểm tra kết quả nghiệp vụ, không chỉ việc mở được ứng dụng.

Các bước có thể tạo kết luận khác nhau:

| Kết quả kiểm tra | Kết luận phù hợp |
|---|---|
| Ứng dụng không áp dụng cho release của test | Dùng chức năng phù hợp môi trường hoặc đánh giá khoảng trống; chưa phải lỗi cấp quyền |
| Ứng dụng áp dụng nhưng phạm vi chưa được triển khai | Xác định phần triển khai còn thiếu theo kế hoạch dự án |
| Phạm vi và điều kiện đã đủ, người dùng thiếu nội dung/quyền cần thiết | Chuyển người phụ trách quyền xử lý đúng nhu cầu |
| Mở ứng dụng được nhưng không có chứng từ đủ điều kiện | Chuẩn bị hoặc sửa dữ liệu kiểm thử |
| Đủ điều kiện nhưng kết quả khác tài liệu | Thu bằng chứng tái hiện và tiếp tục phân tích sai lệch |

## 9. Kiểm chứng nghiệp vụ sau khi xác nhận điều kiện

Giả sử phạm vi kiểm thử đã được xác nhận là mua vật tư nhập kho có định giá. Dùng bộ dữ liệu học tập độc lập:

| Dữ kiện | Giá trị |
|---|---|
| Mã công ty / nhà máy / kho | C100 / P01 / K01 |
| Vật tư / nhà cung cấp | VT01 / NCC01 |
| Đơn mua | PO01, dòng 10 |
| Số lượng đặt | 100 chiếc |
| Giá | 200.000 VND/chiếc |
| Đã nhận | 60 chiếc |
| Hóa đơn đã ghi sổ | 50 chiếc, cùng giá |

Giả định không thuế, phí, ngoại tệ, chênh lệch giá, tồn đầu, xuất kho, hủy hoặc nghiệp vụ khác. Trong mô hình này, giá trị nhận bằng số lượng nhân đơn giá. Các tài khoản dưới đây gọi theo chức năng; số hiệu và cơ chế thực tế phải được xác nhận trong môi trường.

Kỳ vọng sau hai sự kiện:

```text
Giá trị nhận = 60 × 200.000 = 12.000.000 VND.
Giá trị hóa đơn = 50 × 200.000 = 10.000.000 VND.
Lượng đã nhận chưa lập hóa đơn = 60 - 50 = 10 chiếc.
Giá trị tương ứng = 2.000.000 VND.
```

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận hàng | Hàng tồn kho 12.000.000 | GR/IR 12.000.000 |
| Ghi sổ hóa đơn | GR/IR 10.000.000 | Phải trả NCC 10.000.000 |

Trong phạm vi này, tồn là 60 chiếc trị giá 12.000.000 VND; công nợ phát sinh là Có 10.000.000 VND; GR/IR còn Có 2.000.000 VND.

Ứng dụng mở được nhưng hiển thị sai lượng còn lại chưa phải kiểm thử thành công. Cần kiểm tra:

- Có đọc đúng PO01/dòng 10 và đúng mã công ty không?
- Nguồn dữ liệu có lọc đúng trạng thái đã ghi sổ không?
- Lượng, đơn vị và thời điểm dữ liệu có nhất quán không?
- Chứng từ và bút toán có đúng quan hệ tham chiếu không?
- Tài liệu có mô tả cùng loại quy trình và giả định định giá không?

Với môi trường hoặc loại nghiệp vụ khác, bút toán kỳ vọng có thể khác. Lúc đó cần viết lại kỳ vọng từ thiết kế đã xác nhận, thay vì ép hệ thống khớp bộ số minh họa.

## 10. So sánh hai môi trường bằng chứng cứ

Nếu test và production cho kết quả khác, lập bảng khác biệt thay vì chỉ chụp hai màn hình.

| Chiều so sánh | Test | Production | Có thể giải thích sai lệch không? |
|---|---|---|---|
| Sản phẩm/edition | Đã xác nhận | Đã xác nhận | Kiểm tra mức tương đương |
| Release/mức cập nhật | Ghi đầy đủ | Ghi đầy đủ | Đối chiếu tài liệu thay đổi nếu khác |
| Thành phần liên quan | Danh sách có phạm vi | Danh sách có phạm vi | Kiểm tra điều kiện ứng dụng |
| Phạm vi và cấu hình | Trạng thái triển khai | Trạng thái triển khai | Chỉ ra đối tượng khác nhau |
| Dữ liệu chủ/tổ chức | Giá trị có hiệu lực | Giá trị có hiệu lực | Kiểm tra cùng ý nghĩa, không chỉ cùng mã |
| Quyền và ngữ cảnh | Vai trò/phạm vi kiểm tra | Vai trò/phạm vi kiểm tra | Phân biệt quyền với logic nghiệp vụ |
| Dữ liệu giao dịch | Trạng thái đầu vào rõ | Trạng thái đầu vào rõ | Tránh so hai ca khác bản chất |
| Tích hợp và mở rộng | Phiên bản/trạng thái liên quan | Phiên bản/trạng thái liên quan | Kiểm tra thay đổi đầu vào hoặc xử lý |

Không cần sao chép giao dịch thật sang môi trường thử chỉ để tạo hai ảnh giống nhau. Có thể thiết kế dữ liệu thử tương đương về điều kiện và công thức, phù hợp quyền cùng quy định dữ liệu của doanh nghiệp.

Nếu sau khi làm tương đương vẫn khác, hồ sơ này giúp người phân tích kỹ thuật thu hẹp điều kiện gây lỗi. Nếu có khác biệt rõ, phải chứng minh nó thực sự liên quan đến hành vi, không chỉ liệt kê rồi chọn một nguyên nhân thuận tiện.

## 11. Ghi kết luận để người khác kiểm tra lại

Một kết luận hữu ích gồm bốn phần:

```text
Hiện tượng:
Môi trường và phạm vi đã xác nhận:
Bằng chứng cùng điều kiện áp dụng:
Kết luận, phần chưa xác nhận và bước tiếp theo:
```

Ví dụ:

> Môi trường test chưa hiển thị ứng dụng được nêu trong yêu cầu. Đã xác nhận sản phẩm, release và đối chiếu tài liệu tương ứng; chức năng thuộc phạm vi dự án. Trạng thái triển khai và vai trò người dùng còn cần kiểm tra. Chưa kết luận thiếu chức năng sản phẩm. Người phụ trách triển khai và quyền sẽ xác nhận hai điều kiện còn lại trước ca kiểm thử nghiệp vụ.

Kết luận này có giới hạn rõ ràng và hành động cụ thể. Nó tốt hơn câu “SAP không có chức năng đó” khi bằng chứng hiện tại chỉ là người dùng không nhìn thấy ứng dụng.

Khi hoàn tất kiểm thử, thêm mã ca, dữ liệu đầu vào, chứng từ kết quả và thời điểm. Với quy trình liên phân hệ, cần giữ tham chiếu đến cả chứng từ vận hành lẫn kế toán hoặc đối tượng chi phí có liên quan.

## 12. Bài tập tự thực hành

Một người dùng báo rằng môi trường UAT thiếu trường trên dòng đơn mua. Họ gửi ảnh từ một video và đề nghị bật ngay chức năng.

Bạn biết:

- Video không ghi edition hoặc mức cập nhật.
- UAT đã được xác nhận tên sản phẩm nhưng chưa có đủ mức phát hành liên quan.
- Chưa biết trường đó là chuẩn, mở rộng hay thành phần bổ sung.
- Hai ảnh sử dụng loại chứng từ và trạng thái khác nhau.
- Chưa có bằng chứng về vai trò người dùng và phạm vi triển khai.

Hãy trả lời trước khi xem phần đối chiếu:

1. Có thể kết luận nguyên nhân là chưa kích hoạt không?
2. Cần xác nhận những thông tin nào trước?
3. Chọn nguồn tài liệu nào để kiểm tra trường và điều kiện hiển thị?
4. Thiết kế một phép so sánh có ý nghĩa giữa hai trường hợp.
5. Viết kết luận tạm thời trong ba câu.

### Tự đối chiếu

Chưa thể kết luận chưa kích hoạt. Cần hoàn tất định danh UAT; xác định nguồn gốc trường; chọn đúng tài liệu sản phẩm, phiên bản và giao diện; kiểm tra phạm vi, điều kiện triển khai, loại chứng từ, trạng thái, dữ liệu và quyền.

Nếu trường thuộc mở rộng hoặc phần bổ sung, cần tài liệu của đúng thành phần và bản triển khai, không chỉ trợ giúp chuẩn ERP. Nếu là trường chuẩn, đọc điều kiện và ngữ cảnh sử dụng của phiên bản tương ứng.

Phép so sánh phải dùng cùng loại chứng từ, trạng thái, phạm vi tổ chức và dữ liệu đủ điều kiện, rồi mới phân tích khác biệt giao diện/quyền hoặc phiên bản. Không cần bật chức năng để tạo phép so sánh này.

Một kết luận tạm thời phù hợp:

> UAT chưa hiển thị trường được thấy trong video, nhưng bối cảnh hai trường hợp chưa tương đương. Cần xác nhận mức phần mềm, nguồn gốc trường và điều kiện tài liệu, sau đó so cùng loại chứng từ, trạng thái, dữ liệu và quyền. Chưa có căn cứ đề xuất kích hoạt chức năng hoặc kết luận lỗi sản phẩm.

## 13. Tiêu chí hoàn tất việc kiểm tra nền tảng

Bạn đã có cơ sở tiếp tục cấu hình hoặc phân tích khi định danh được môi trường, chọn được tài liệu đúng điều kiện, phân biệt được khả năng sản phẩm với phạm vi triển khai và xác nhận được những điều kiện cần cho ca nghiệp vụ.

Thông tin chưa xác nhận phải có người phụ trách cùng bước kiểm tra tiếp theo. Sau đó, kết luận cuối cùng dựa trên trạng thái, chứng từ, số lượng và giá trị thực tế của quy trình. Việc biết phiên bản là điểm bắt đầu để đặt đúng phép kiểm tra; bằng chứng nghiệp vụ mới cho biết môi trường đang đáp ứng yêu cầu đến đâu.